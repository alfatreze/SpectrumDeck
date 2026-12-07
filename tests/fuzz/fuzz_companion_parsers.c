#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

#include "catalog_reader.h"
#include "controls_launch.h"
#include "native_ioctl_service.h"

/* Standard reflected CRC-32 matching catalog_reader.c and controls_launch.c. */
static uint32_t crc32_calc(const uint8_t *p, size_t n) {
    uint32_t crc = 0xffffffffu;
    for (size_t i = 0; i < n; ++i) {
        crc ^= p[i];
        for (int b = 0; b < 8; ++b)
            crc = (crc >> 1) ^ (0xedb88320u & -(crc & 1u));
    }
    return crc ^ 0xffffffffu;
}

static void write_u16(uint8_t *p, uint16_t v) {
    p[0] = (uint8_t)(v & 0xffu);
    p[1] = (uint8_t)((v >> 8) & 0xffu);
}

static void write_u32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xffu);
    p[1] = (uint8_t)((v >> 8) & 0xffu);
    p[2] = (uint8_t)((v >> 16) & 0xffu);
    p[3] = (uint8_t)((v >> 24) & 0xffu);
}

static uint32_t read_u32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

/* PRNG (xorshift64*) for deterministic structure-aware fuzzing. */
static uint64_t rng_state = 0x517cc1b727220a95ULL;
static uint64_t rng_next(void) {
    uint64_t x = rng_state;
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    rng_state = x;
    return x * 2685821657736338717ULL;
}

/* Guarded allocation: data ends flush against a PROT_NONE guard page. */
typedef struct {
    uint8_t *map_base;
    size_t map_len;
    const uint8_t *data;
    size_t len;
} guard_buf;

static guard_buf guard_alloc(const uint8_t *src, size_t len) {
    long ps_raw = sysconf(_SC_PAGESIZE);
    size_t ps = ps_raw > 0 ? (size_t)ps_raw : 4096u;
    size_t data_pages = (len == 0) ? 1u : ((len + ps - 1u) / ps);
    size_t total = (data_pages + 1u) * ps;
    uint8_t *base = (uint8_t *)mmap(NULL, total, PROT_READ | PROT_WRITE,
                                    MAP_PRIVATE | MAP_ANON, -1, 0);
    if (base == MAP_FAILED) {
        perror("mmap");
        abort();
    }
    if (mprotect(base + data_pages * ps, ps, PROT_NONE) != 0) {
        perror("mprotect");
        abort();
    }
    uint8_t *start = base + data_pages * ps - len;
    if (len > 0 && src != NULL) memcpy(start, src, len);
    guard_buf g = {base, total, start, len};
    return g;
}

static void guard_free(guard_buf *g) {
    if (g->map_base) {
        munmap(g->map_base, g->map_len);
        g->map_base = NULL;
    }
}

/* Catalog read callbacks operating on a PROT_NONE-guarded buffer. */
typedef struct {
    const uint8_t *buf;
    uint32_t len;
    uint32_t calls;
    uint32_t pending_mod;
    bool inject_io;
} cat_ctx;

static bool cat_read_sync(void *ctx_p, uint32_t off, void *out, uint32_t n) {
    cat_ctx *ctx = (cat_ctx *)ctx_p;
    if (n > 256u) {
        fprintf(stderr, "BUG: catalog callback exceeded 256-byte contract (%u)\n", n);
        abort();
    }
    if (ctx->inject_io && ((ctx->calls++ & 31u) == 17u)) return false;
    if (off > ctx->len || n > ctx->len - off) return false;
    memcpy(out, ctx->buf + off, n);
    return true;
}

static sd_catalog_result cat_read_poll(void *ctx_p, uint32_t off, void *out, uint32_t n) {
    cat_ctx *ctx = (cat_ctx *)ctx_p;
    if (n > 256u) {
        fprintf(stderr, "BUG: catalog poll callback exceeded 256-byte contract (%u)\n", n);
        abort();
    }
    ctx->calls++;
    if (ctx->pending_mod && (ctx->calls % ctx->pending_mod) == 0u) return SD_CAT_PENDING;
    if (off > ctx->len || n > ctx->len - off) return SD_CAT_IO;
    memcpy(out, ctx->buf + off, n);
    return SD_CAT_OK;
}

static void catalog_repair_crcs(uint8_t *buf, size_t len) {
    if (len < 64u) return;
    write_u32(buf + 52u, (len > 64u) ? crc32_calc(buf + 64u, len - 64u) : crc32_calc(buf, 0));
    memset(buf + 56u, 0, 4);
    write_u32(buf + 56u, crc32_calc(buf, 64u));
}

static uint32_t interesting_u32(uint32_t orig) {
    static const uint32_t edge[] = {
        0u, 1u, 2u, 63u, 64u, 65u, 79u, 80u, 81u, 255u, 256u, 808u, 8336u,
        0x7fffffffu, 0x80000000u, 0xffffffbfu, 0xffffffc0u, 0xfffffffeu, 0xffffffffu
    };
    uint64_t r = rng_next();
    switch (r % 5u) {
    case 0: return edge[(r >> 8) % (sizeof(edge) / sizeof(edge[0]))];
    case 1: return orig ^ (1u << ((r >> 16) & 31u));
    case 2: return orig + (uint32_t)((int32_t)((r >> 16) % 129u) - 64);
    case 3: return (uint32_t)(r >> 32);
    default: return orig & 0x0000ffffu;
    }
}

static void verify_open_catalog_invariants(sd_catalog *c, size_t buf_len) {
    assert(c->valid);
    assert(c->file_bytes == (uint32_t)buf_len);
    assert(c->game_offset == 64u);
    assert(c->game_stride >= 64u);
    assert(c->release_stride >= 80u);
    assert((uint64_t)c->release_offset == 64ULL + (uint64_t)c->games * c->game_stride);
    assert((uint64_t)c->string_offset == (uint64_t)c->release_offset + (uint64_t)c->releases * c->release_stride);
    assert((uint64_t)c->string_offset + c->string_bytes +
           (c->has_nav ? 248ULL : 0ULL) +
           (c->has_ctl ? 16ULL + (uint64_t)c->ctl_count * c->ctl_stride : 0ULL) == c->file_bytes);
    if (c->has_ctl) {
        sd_ctl_entry ce;
        memset(&ce, 0, sizeof(ce));
        (void)sd_catalog_find_controls(c, 0, &ce);
    }
    if (c->has_nav) {
        for (unsigned i = 0; i < 27u; ++i) {
            assert(c->az_jump[i] == 0xffffffffu || c->az_jump[i] < c->games);
        }
        for (unsigned i = 0; i < 32u; ++i) {
            assert(c->collection_names[i] == 0xffffffffu || c->collection_names[i] < c->string_bytes);
        }
    }

    sd_catalog_page page;
    memset(&page, 0, sizeof(page));
    if (c->games > 0) {
        sd_catalog_result pr = sd_catalog_get_page(c, 0, &page);
        if (pr == SD_CAT_OK) {
            assert(page.count <= SD_CATALOG_PAGE_ROWS);
            for (uint8_t i = 0; i < page.count; ++i) {
                assert(page.rows[i].title[0] != '\0');
                assert(memchr(page.rows[i].title, '\0', sizeof(page.rows[i].title)) != NULL);
            }
        }
    }
    if (c->releases > 0) {
        sd_catalog_release rel;
        memset(&rel, 0, sizeof(rel));
        sd_catalog_result rr = sd_catalog_get_release(c, 0, &rel);
        if (rr == SD_CAT_OK) {
            assert(rel.bytes != 0);
            assert(memchr(rel.path, '\0', sizeof(rel.path)) != NULL);
        }
    }
}

static void fuzz_catalog(const uint8_t *seed, size_t seed_len) {
    uint8_t minimal[64];
    memset(minimal, 0, sizeof(minimal));
    memcpy(minimal, "SDEKIDX1", 8);
    write_u16(minimal + 8u, 1u);
    write_u32(minimal + 12u, 64u);
    write_u32(minimal + 16u, 64u);
    write_u32(minimal + 32u, 64u);
    write_u32(minimal + 36u, 64u);
    write_u32(minimal + 40u, 64u);
    write_u16(minimal + 48u, 64u);
    write_u16(minimal + 50u, 80u);
    catalog_repair_crcs(minimal, sizeof(minimal));

    uint8_t *work = (uint8_t *)malloc(seed_len + 256u);
    assert(work != NULL);

    for (unsigned iter = 0; iter < 4200u; ++iter) {
        bool use_seed = (seed != NULL && seed_len >= 64u && (iter % 5u) != 0u);
        size_t base_len = use_seed ? seed_len : sizeof(minimal);
        memcpy(work, use_seed ? seed : minimal, base_len);
        size_t len = base_len;

        if (iter == 0u || iter == 1u) {
            /* Clean baseline checks first */
        } else {
            unsigned muts = 1u + (unsigned)(rng_next() % 3u);
            for (unsigned m = 0; m < muts; ++m) {
                uint64_t r = rng_next();
                if ((r % 10u) == 0u && len > 8u) {
                    /* Truncate or slightly grow */
                    if ((r & 0x100u) && base_len == seed_len) {
                        len = 1u + (size_t)(rng_next() % base_len);
                    } else if (len + 16u <= seed_len + 256u) {
                        memset(work + len, (int)(r & 0xffu), 16u);
                        len += 16u;
                    }
                } else if (len >= 64u && (r % 3u) != 0u) {
                    /* Header word/u16 field mutation */
                    static const size_t u32_offs[] = {12, 16, 20, 24, 28, 32, 36, 40, 44, 60};
                    if ((r & 0x200u) && len >= 64u) {
                        size_t off = u32_offs[(r >> 12) % 10u];
                        write_u32(work + off, interesting_u32(read_u32(work + off)));
                    } else {
                        size_t off = (size_t)(rng_next() % len);
                        work[off] ^= (uint8_t)(1u << ((r >> 20) & 7u));
                    }
                } else if (len > 64u) {
                    /* Deep record / string pool mutation */
                    size_t off = 64u + (size_t)(rng_next() % (len - 64u));
                    if (off + 4u <= len && (r & 0x400u)) {
                        write_u32(work + off, interesting_u32(read_u32(work + off)));
                    } else {
                        work[off] = (uint8_t)(rng_next() & 0xffu);
                    }
                }
            }
            if ((iter % 7u) != 0u) catalog_repair_crcs(work, len);
        }

        guard_buf g = guard_alloc(work, len);
        cat_ctx ctx = {g.data, (uint32_t)g.len, 0u, 0u, false};
        sd_catalog cat;
        memset(&cat, 0, sizeof(cat));
        sd_catalog_result r = sd_catalog_open(&cat, cat_read_sync, &ctx, (uint32_t)g.len);
        if (r == SD_CAT_OK) {
            verify_open_catalog_invariants(&cat, g.len);
        }

        /* Also exercise async mount + page + release under PROT_NONE + PENDING stalls */
        if ((iter % 4u) == 0u) {
            cat_ctx actx = {g.data, (uint32_t)g.len, 0u, 3u, false};
            sd_catalog acat;
            sd_catalog_mount m;
            memset(&acat, 0, sizeof(acat));
            sd_catalog_mount_begin_async(&m, &acat, cat_read_poll, &actx, (uint32_t)g.len);
            sd_catalog_result mr = SD_CAT_PENDING;
            for (unsigned step = 0; step < 5000u && mr == SD_CAT_PENDING; ++step) {
                mr = sd_catalog_mount_step(&m, 4u);
            }
            if (mr == SD_CAT_OK && acat.games > 0) {
                sd_catalog_page pg;
                sd_catalog_page_read pr;
                sd_catalog_page_begin(&pr, &acat, cat_read_poll, 0, &pg);
                sd_catalog_result pgr = SD_CAT_PENDING;
                for (unsigned step = 0; step < 1000u && pgr == SD_CAT_PENDING; ++step) {
                    pgr = sd_catalog_page_step(&pr, 3u);
                }
            }
        }
        guard_free(&g);
    }
    free(work);
}

static size_t build_sdcp_seed(uint8_t *out) {
    /* Valid 64B header + 1 action(24) + 1 binding(8) + 0 steps + 8B length-prefixed text = 104B */
    memset(out, 0, 128u);
    memcpy(out, "SDCP", 4);
    write_u16(out + 4u, 1u);
    write_u16(out + 6u, 64u);
    write_u32(out + 8u, 104u);
    write_u16(out + 48u, 0u);  /* flags */
    write_u16(out + 50u, 1u);  /* actions */
    write_u16(out + 52u, 1u);  /* bindings */
    write_u16(out + 54u, 0u);  /* steps (behavior=0 requires 0 steps) */
    out[56] = 1u;              /* layers */
    out[57] = 1u;              /* default_layer_count */
    out[58] = 60u;             /* escape_frames in 18..120 */
    out[59] = 0u;
    write_u16(out + 60u, 1u);  /* escape_mask (bit 0) */
    write_u16(out + 62u, 8u);  /* text_bytes: 4 length-prefixed 1-char strings */
    /* Action 0 at 64: u16 id=4, u16 label=6, u8 beh=0, u8 joy=0, u16 frames=1, u16 first_step=0, u16 steps=0, u64 keys=1 */
    write_u16(out + 64u, 4u);
    write_u16(out + 66u, 6u);
    write_u16(out + 70u, 1u);  /* frames at +6 */
    write_u32(out + 76u, 1u);  /* keys lo at +12 */
    /* Binding 0 at 88: buttons=2 (disjoint from escape=1), layer=0, action=0 */
    write_u16(out + 88u, 2u);
    /* Text pool at 96..103: [1,'p'], [1,'n'], [1,'a'], [1,'b'] */
    out[96] = 1u; out[97] = 'p';
    out[98] = 1u; out[99] = 'n';
    out[100] = 1u; out[101] = 'a';
    out[102] = 1u; out[103] = 'b';
    write_u32(out + 12u, crc32_calc(out, 104u));
    return 104u;
}

static size_t build_sdlr_seed(uint8_t *out) {
    /* Valid 96B header + 1 terminal op(16) = 112B */
    memset(out, 0, 128u);
    memcpy(out, "SDLR", 4);
    write_u16(out + 4u, 1u);
    write_u16(out + 6u, 96u);
    write_u32(out + 8u, 112u);
    out[80] = 1u;
    out[81] = 1u;
    write_u16(out + 82u, 1u);
    write_u32(out + 84u, 100u);
    out[96] = 11u; /* terminal opcode >= 11 */
    write_u32(out + 12u, crc32_calc(out, 112u));
    return 112u;
}

static void fuzz_controls_launch(void) {
    uint8_t sdcp[128], sdlr[128], work[512];
    size_t sdcp_len = build_sdcp_seed(sdcp);
    size_t sdlr_len = build_sdlr_seed(sdlr);

    for (unsigned iter = 0; iter < 4200u; ++iter) {
        bool is_recipe = (iter & 1u) != 0u;
        size_t len = is_recipe ? sdlr_len : sdcp_len;
        memcpy(work, is_recipe ? sdlr : sdcp, len);

        if (iter >= 2u) {
            unsigned muts = 1u + (unsigned)(rng_next() % 3u);
            for (unsigned m = 0; m < muts; ++m) {
                uint64_t r = rng_next();
                if ((r % 9u) == 0u) {
                    if ((r & 0x100u) && len > 1u) len = 1u + (size_t)(rng_next() % len);
                    else if (len + 16u <= sizeof(work)) {
                        memset(work + len, (int)(r & 0xffu), 16u);
                        len += 16u;
                    }
                } else if (len >= 16u && (r & 0x200u)) {
                    size_t off = (size_t)(rng_next() % (len - 1u));
                    if (off + 4u <= len && (r & 0x400u)) {
                        write_u32(work + off, interesting_u32(read_u32(work + off)));
                    } else if (off + 2u <= len) {
                        uint16_t cur = (uint16_t)(work[off] | ((uint16_t)work[off + 1u] << 8));
                        write_u16(work + off, (uint16_t)interesting_u32(cur));
                    }
                } else if (len > 0u) {
                    work[rng_next() % len] ^= (uint8_t)(1u << ((r >> 16) & 7u));
                }
            }
            if ((iter % 7u) != 0u && len >= 16u) {
                memset(work + 12u, 0, 4);
                write_u32(work + 12u, crc32_calc(work, len));
            }
        }

        guard_buf g = guard_alloc(work, len);
        sd_controls_launch cl;
        memset(&cl, 0, sizeof(cl));
        bool opened = sd_controls_launch_open(&cl, g.data, g.len);
        if (iter < 2u) assert(opened);
        if (opened) {
            assert(cl.length == g.len);
            if (cl.kind == 1u) {
                for (uint16_t i = 0; i < cl.actions; ++i) {
                    sd_control_action a;
                    assert(sd_control_get_action(&cl, i, &a));
                    assert((uint32_t)a.first_step + a.steps <= cl.steps);
                }
                for (uint16_t i = 0; i < cl.bindings; ++i) {
                    sd_control_binding b;
                    assert(sd_control_get_binding(&cl, i, &b));
                    assert(b.action < cl.actions);
                }
                for (uint16_t i = 0; i < cl.steps; ++i) {
                    sd_control_step s;
                    assert(sd_control_get_step(&cl, i, &s));
                }
            } else if (cl.kind == 2u) {
                for (uint16_t i = 0; i < cl.steps; ++i) {
                    sd_launch_op op;
                    assert(sd_launch_get_op(&cl, i, &op));
                    assert(op.opcode <= 12u);
                }
            } else {
                abort();
            }
        }
        guard_free(&g);
    }
}

/* Adversarial native_ioctl_service exercise */
typedef struct {
    uint32_t calls;
    uint32_t step_budget;
    uint32_t delay_polls;
    bool allow_claim;
    bool allow_release;
    bool inject_read_fail;
    bool inject_write_fail;
    uint32_t remote_error;
} ioctl_ctx;

static bool io_claim(void *p) {
    ioctl_ctx *c = (ioctl_ctx *)p;
    c->calls++;
    return c->allow_claim;
}
static bool io_release(void *p) {
    ioctl_ctx *c = (ioctl_ctx *)p;
    c->calls++;
    return c->allow_release;
}
static bool io_read(void *p, uint32_t rel, uint32_t *out) {
    ioctl_ctx *c = (ioctl_ctx *)p;
    c->calls++;
    if (c->inject_read_fail) return false;
    if (rel == SD_NATIVE_COMPLETE) *out = (c->calls > c->delay_polls) ? 1u : 0u;
    else if (rel == SD_NATIVE_DOWNLOAD) *out = (c->calls > c->delay_polls) ? 0u : 1u;
    else if (rel == SD_NATIVE_ERROR_INDEX) *out = c->remote_error;
    else *out = 0u;
    return true;
}
static bool io_write(void *p, uint32_t rel, uint32_t val) {
    (void)rel; (void)val;
    ioctl_ctx *c = (ioctl_ctx *)p;
    c->calls++;
    return !c->inject_write_fail;
}

static void fuzz_native_ioctl(void) {
    for (unsigned iter = 0; iter < 1200u; ++iter) {
        uint64_t r = rng_next();
        ioctl_ctx ctx = {
            0u, (uint32_t)(r % 12u), (uint32_t)((r >> 8) % 10u),
            ((r >> 16) & 3u) != 0u, ((r >> 18) & 3u) != 0u,
            ((r >> 20) & 15u) == 0u, ((r >> 24) & 15u) == 0u,
            (uint32_t)((r >> 28) & 7u)
        };
        sd_native_ioctl_ops ops = {io_claim, io_release, io_read, io_write};
        sd_native_ioctl_service svc;
        assert(sd_native_ioctl_init(&svc, ops, &ctx));

        sd_native_ioctl_request req = {
            (r & 0x100000000ULL) ? ((1ULL << 48) - 64ULL) : (uint64_t)((r >> 32) & 0xffffffffu),
            (uint32_t)interesting_u32(1024u),
            (uint16_t)(r & 0xffffu),
            (uint8_t)((r >> 16) & 0xffu),
            ((r >> 24) & 7u) == 0u
        };
        uint32_t now = (r & 0x200000000ULL) ? 0xffffff00u : 100u;
        uint32_t timeout = 1u + (uint32_t)((r >> 40) % 500u);
        if (sd_native_ioctl_begin(&svc, req, now, timeout)) {
            for (unsigned s = 0; s < 32u; ++s) {
                uint32_t before = ctx.calls;
                uint32_t budget = (uint32_t)((rng_next()) % 12u);
                sd_native_ioctl_result res = sd_native_ioctl_step(&svc, now + s * 40u, budget);
                uint32_t spent = ctx.calls - before;
                uint32_t cap = budget < SD_NATIVE_STEP_MAX ? budget : SD_NATIVE_STEP_MAX;
                assert(spent <= cap);
                if (s == 3u && (r & 0x400000000ULL)) sd_native_ioctl_cancel(&svc);
                if (res != SD_NATIVE_PENDING && res != SD_NATIVE_IDLE) break;
            }
        }
    }
}

int main(int argc, char **argv) {
    uint8_t *seed = NULL;
    size_t seed_len = 0;
    if (argc > 1) {
        FILE *f = fopen(argv[1], "rb");
        if (f) {
            fseek(f, 0, SEEK_END);
            long sz = ftell(f);
            fseek(f, 0, SEEK_SET);
            if (sz > 0) {
                seed_len = (size_t)sz;
                seed = (uint8_t *)malloc(seed_len);
                assert(seed != NULL);
                assert(fread(seed, 1, seed_len, f) == seed_len);
            }
            fclose(f);
        }
    }
    fuzz_catalog(seed, seed_len);
    fuzz_controls_launch();
    fuzz_native_ioctl();
    free(seed);
    printf("OK: 9600 structure-aware fuzz cases passed (ASan+UBSan+PROT_NONE)\n");
    return 0;
}
