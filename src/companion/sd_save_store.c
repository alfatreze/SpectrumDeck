/* SPDX-License-Identifier: MIT
 * Zero-allocation streaming dual-generation A/B CRC32 persistence engine over 16 KiB BRAM.
 */
#include "sd_save_store.h"

#include <stddef.h>

static const uint8_t k_save_magic[8] = {'S', 'D', 'E', 'K', 'S', 'A', 'V', '1'};

static void save_memset(void *dst, uint8_t v, uint32_t n) {
    uint8_t *p = (uint8_t *)dst;
    for (uint32_t i = 0u; i < n; i++) {
        p[i] = v;
    }
}

static void save_memcpy(void *dst, const void *src, uint32_t n) {
    uint8_t *d = (uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    for (uint32_t i = 0u; i < n; i++) {
        d[i] = s[i];
    }
}

static int save_memcmp(const void *a, const void *b, uint32_t n) {
    const uint8_t *pa = (const uint8_t *)a;
    const uint8_t *pb = (const uint8_t *)b;
    for (uint32_t i = 0u; i < n; i++) {
        if (pa[i] != pb[i]) {
            return (int)pa[i] - (int)pb[i];
        }
    }
    return 0;
}

static uint16_t rd_u16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static uint32_t rd_u32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static void wr_u16(uint8_t *p, uint16_t v) {
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)((v >> 8) & 0xFFu);
}

static void wr_u32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)((v >> 8) & 0xFFu);
    p[2] = (uint8_t)((v >> 16) & 0xFFu);
    p[3] = (uint8_t)((v >> 24) & 0xFFu);
}

static uint32_t crc32_update(uint32_t crc, const uint8_t *data, uint32_t len) {
    for (uint32_t i = 0u; i < len; i++) {
        crc ^= (uint32_t)data[i];
        for (uint32_t b = 0u; b < 8u; b++) {
            uint32_t mask = (uint32_t)-(int32_t)(crc & 1u);
            crc = (crc >> 1) ^ (0xEDB88320u & mask);
        }
    }
    return crc;
}

uint32_t sd_save_crc32(const uint8_t *data, uint32_t len) {
    return ~crc32_update(0xFFFFFFFFu, data, len);
}

static sd_btn_binding mk_bind(uint8_t kind, uint8_t behav, uint8_t code, uint8_t flags) {
    sd_btn_binding b;
    b.kind = kind;
    b.behavior = behav;
    b.code = code;
    b.flags = flags;
    return b;
}

static void set_action(sd_quick_action *act, sd_btn_binding b, const char *label) {
    act->bind = b;
    save_memset(act->label, 0u, (uint32_t)sizeof(act->label));
    if (!label) return;
    for (uint32_t i = 0u; i + 1u < (uint32_t)sizeof(act->label) && label[i] != '\0'; i++) {
        act->label[i] = label[i];
    }
}

void sd_save_fill_preset(uint8_t preset_id, sd_btn_binding out_bindings[SD_SAVE_MAX_BUTTONS],
                         sd_quick_action out_actions[SD_SAVE_MAX_ACTIONS]) {
    if (!out_bindings) return;
    switch (preset_id) {
    case SD_PRESET_SINCLAIR_1:
        out_bindings[0] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 21u, 0u); /* 9 (Up) */
        out_bindings[1] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 22u, 0u); /* 8 (Down) */
        out_bindings[2] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 24u, 0u); /* 6 (Left) */
        out_bindings[3] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 23u, 0u); /* 7 (Right) */
        out_bindings[4] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 20u, 0u); /* 0 (Fire) */
        out_bindings[5] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 30u, 0u); /* ENTER */
        out_bindings[6] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 15u, 0u); /* 1 */
        out_bindings[7] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 16u, 0u); /* 2 */
        break;
    case SD_PRESET_SINCLAIR_2:
        out_bindings[0] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 18u, 0u); /* 4 (Up) */
        out_bindings[1] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 17u, 0u); /* 3 (Down) */
        out_bindings[2] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 15u, 0u); /* 1 (Left) */
        out_bindings[3] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 16u, 0u); /* 2 (Right) */
        out_bindings[4] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 19u, 0u); /* 5 (Fire) */
        out_bindings[5] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 30u, 0u); /* ENTER */
        out_bindings[6] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 24u, 0u); /* 6 */
        out_bindings[7] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 23u, 0u); /* 7 */
        break;
    case SD_PRESET_CURSOR:
        out_bindings[0] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 23u, 0u); /* 7 (Up) */
        out_bindings[1] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 24u, 0u); /* 6 (Down) */
        out_bindings[2] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 19u, 0u); /* 5 (Left) */
        out_bindings[3] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 22u, 0u); /* 8 (Right) */
        out_bindings[4] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 20u, 0u); /* 0 (Fire) */
        out_bindings[5] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 30u, 0u); /* ENTER */
        out_bindings[6] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 15u, 0u); /* 1 */
        out_bindings[7] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 16u, 0u); /* 2 */
        break;
    case SD_PRESET_QAOP_SPACE:
        out_bindings[0] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 10u, 0u); /* Q (Up) */
        out_bindings[1] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 5u, 0u);  /* A (Down) */
        out_bindings[2] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 26u, 0u); /* O (Left) */
        out_bindings[3] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 25u, 0u); /* P (Right) */
        out_bindings[4] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 35u, 0u); /* SPACE (Fire) */
        out_bindings[5] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 30u, 0u); /* ENTER */
        out_bindings[6] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 20u, 0u); /* 0 */
        out_bindings[7] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 37u, 0u); /* M */
        break;
    case SD_PRESET_KEMPSTON:
    default:
        out_bindings[0] = mk_bind(SD_BIND_KEMPSTON, SD_BEHAV_HOLD, 3u, 0u); /* Up */
        out_bindings[1] = mk_bind(SD_BIND_KEMPSTON, SD_BEHAV_HOLD, 2u, 0u); /* Down */
        out_bindings[2] = mk_bind(SD_BIND_KEMPSTON, SD_BEHAV_HOLD, 1u, 0u); /* Left */
        out_bindings[3] = mk_bind(SD_BIND_KEMPSTON, SD_BEHAV_HOLD, 0u, 0u); /* Right */
        out_bindings[4] = mk_bind(SD_BIND_KEMPSTON, SD_BEHAV_HOLD, 4u, 0u); /* Fire 1 */
        out_bindings[5] = mk_bind(SD_BIND_KEMPSTON, SD_BEHAV_HOLD, 5u, 0u); /* Fire 2 */
        out_bindings[6] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 20u, 0u);  /* 0 */
        out_bindings[7] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 36u, 0u);  /* SYM */
        break;
    }
    out_bindings[8] = mk_bind(SD_BIND_RADIAL, SD_BEHAV_HOLD, 0u, 0u);  /* L -> Quick Wheel */
    out_bindings[9] = mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 35u, 0u); /* R -> SPACE */

    if (out_actions) {
        set_action(&out_actions[0], mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_PULSE, 15u, 0u), "KEY 1");
        set_action(&out_actions[1], mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_PULSE, 16u, 0u), "KEY 2");
        set_action(&out_actions[2], mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_PULSE, 35u, 0u), "SPACE");
        set_action(&out_actions[3], mk_bind(SD_BIND_ZX_KEY, SD_BEHAV_PULSE, 30u, 0u), "ENTER");
    }
}

void sd_save_defaults(sd_persist_data *data) {
    if (!data) return;
    save_memset(data, 0u, (uint32_t)sizeof(*data));
    data->global.escape_mode = SD_ESC_START_HOLD_500;
    data->global.border_mode = 0u;
    data->global.fast_tape = 0u;
    data->global.tape_sound = 0u;
    data->global.psg_mode = 0u;
    data->global.psg_stereo = 0u;
    data->global.stereo_mix = 0u;
    data->global.cpu_speed = 0u;
    data->global.default_preset = SD_PRESET_KEMPSTON;
    data->global.audio_fx = 0u;
    data->global.audio_fx_level = SD_AUDIO_FX_LVL_BOOST;
    data->global.ula_plus = 0u;
    data->global.video_fx = 0u;
    data->global.vkb_shortcut = SD_VKB_SELECT_HOLD;
    data->global.wheel_shortcut = SD_WHEEL_L_R;
    data->profile_count = 0u;
}

static bool validate_gen_slot(const sd_save_store *st, uint8_t slot, uint32_t *out_gen, uint32_t *out_len) {
    uint8_t hdr[SD_SAVE_HDR_BYTES];
    uint32_t base = (uint32_t)slot * SD_SAVE_GEN_BYTES;
    if (!st->ops.read_bytes(st->ctx, base, hdr, SD_SAVE_HDR_BYTES)) return false;
    if (save_memcmp(hdr, k_save_magic, 8u) != 0) return false;
    uint16_t ver = rd_u16(hdr + 8u);
    uint32_t gen = rd_u32(hdr + 12u);
    uint32_t plen = rd_u32(hdr + 16u);
    uint32_t pcrc = rd_u32(hdr + 20u);
    uint32_t hcrc = rd_u32(hdr + 24u);
    if (ver != SD_SAVE_VERSION || plen < 20u || plen > SD_SAVE_MAX_PAYLOAD) return false;
    if (sd_save_crc32(hdr, 24u) != hcrc) return false;

    uint8_t chunk[256];
    uint32_t off = 0u;
    uint32_t crc = 0xFFFFFFFFu;
    while (off < plen) {
        uint32_t n = plen - off;
        if (n > (uint32_t)sizeof(chunk)) n = (uint32_t)sizeof(chunk);
        if (!st->ops.read_bytes(st->ctx, base + SD_SAVE_HDR_BYTES + off, chunk, n)) return false;
        if (off == 0u) {
            uint8_t count = chunk[16];
            uint32_t expect_len = 20u + (uint32_t)count * (uint32_t)sizeof(sd_release_profile);
            if (count > SD_SAVE_MAX_PROFILES || expect_len != plen) return false;
        }
        crc = crc32_update(crc, chunk, n);
        off += n;
    }
    if ((~crc) != pcrc) return false;
    *out_gen = gen;
    *out_len = plen;
    return true;
}

static bool load_payload_stream(sd_save_store *st, uint8_t slot, uint32_t plen) {
    uint32_t base = (uint32_t)slot * SD_SAVE_GEN_BYTES + SD_SAVE_HDR_BYTES;
    uint8_t phdr[20];
    (void)plen;
    sd_save_defaults(&st->data);
    if (!st->ops.read_bytes(st->ctx, base, phdr, 20u)) return false;
    save_memcpy(&st->data.global, phdr, 16u);
    if (st->data.global.escape_mode > SD_ESC_L_START_300) st->data.global.escape_mode = SD_ESC_START_HOLD_500;
    if (st->data.global.vkb_shortcut > SD_VKB_OFF) st->data.global.vkb_shortcut = SD_VKB_SELECT_HOLD;
    if (st->data.global.wheel_shortcut > SD_WHEEL_BUTTON_ONLY) st->data.global.wheel_shortcut = SD_WHEEL_L_R;
    if (st->data.global.default_preset >= SD_PRESET_CUSTOM) st->data.global.default_preset = SD_PRESET_KEMPSTON;
    if (st->data.global.cpu_speed > 4u) st->data.global.cpu_speed = 0u;
    if (st->data.global.stereo_mix > 3u) st->data.global.stereo_mix = 0u;
    if (st->data.global.audio_fx >= SD_AUDIO_FX_COUNT) st->data.global.audio_fx = 0u;
    if (st->data.global.audio_fx_level >= SD_AUDIO_FX_LVL_COUNT) st->data.global.audio_fx_level = SD_AUDIO_FX_LVL_NORMAL;
    st->data.global.ula_plus &= 1u;
    if (st->data.global.video_fx >= SD_VIDEO_FX_COUNT) st->data.global.video_fx = 0u;
    uint8_t cnt = phdr[16];
    if (cnt > SD_SAVE_MAX_PROFILES) cnt = SD_SAVE_MAX_PROFILES;
    st->data.profile_count = cnt;
    for (uint8_t i = 0u; i < cnt; i++) {
        uint32_t off = 20u + (uint32_t)i * (uint32_t)sizeof(sd_release_profile);
        if (!st->ops.read_bytes(st->ctx, base + off, (uint8_t *)&st->data.profiles[i],
                                (uint32_t)sizeof(sd_release_profile))) {
            return false;
        }
    }
    return true;
}

sd_save_status sd_save_load(sd_save_store *st, const sd_save_ops *ops, void *ctx) {
    if (!st) return SD_SAVE_DEFAULTED;
    save_memset(st, 0u, (uint32_t)sizeof(*st));
    if (ops) st->ops = *ops;
    st->ctx = ctx;
    sd_save_defaults(&st->data);

    if (!st->ops.read_bytes) {
        st->last_status = SD_SAVE_DEFAULTED;
        return st->last_status;
    }

    uint32_t gen[2] = {0u, 0u};
    uint32_t len[2] = {0u, 0u};
    bool ok[2] = {false, false};
    ok[0] = validate_gen_slot(st, 0u, &gen[0], &len[0]);
    ok[1] = validate_gen_slot(st, 1u, &gen[1], &len[1]);

    if (!ok[0] && !ok[1]) {
        st->active_gen = 0u;
        st->active_slot = 1u;
        st->last_status = SD_SAVE_DEFAULTED;
        return st->last_status;
    }

    uint8_t pick = 0u;
    sd_save_status status = SD_SAVE_OK;
    if (ok[0] && ok[1]) {
        pick = (gen[1] >= gen[0]) ? 1u : 0u;
    } else {
        pick = ok[1] ? 1u : 0u;
        uint8_t other = (uint8_t)(1u - pick);
        uint32_t other_base = (uint32_t)other * SD_SAVE_GEN_BYTES;
        uint8_t hdr8[8] = {0u};
        bool blank = true;
        if (st->ops.read_bytes(st->ctx, other_base, hdr8, 8u)) {
            for (uint32_t i = 0u; i < 8u; i++) {
                if (hdr8[i] != 0xFFu) {
                    blank = false;
                    break;
                }
            }
        }
        status = blank ? SD_SAVE_OK : SD_SAVE_RECOVERED_PREV;
    }

    if (load_payload_stream(st, pick, len[pick])) {
        st->active_gen = gen[pick];
        st->active_slot = pick;
        st->last_status = status;
        return status;
    }

    sd_save_defaults(&st->data);
    st->active_gen = 0u;
    st->active_slot = 1u;
    st->last_status = SD_SAVE_DEFAULTED;
    return st->last_status;
}

sd_save_status sd_save_commit(sd_save_store *st) {
    if (!st || !st->ops.write_bytes || !st->ops.read_bytes) {
        if (st) st->last_status = SD_SAVE_SESSION_ONLY;
        return SD_SAVE_SESSION_ONLY;
    }
    if (st->ops.is_ready && !st->ops.is_ready(st->ctx)) {
        st->last_status = SD_SAVE_SESSION_ONLY;
        return SD_SAVE_SESSION_ONLY;
    }

    uint8_t next_slot = (uint8_t)(1u - (st->active_slot & 1u));
    uint32_t base = (uint32_t)next_slot * SD_SAVE_GEN_BYTES;
    uint32_t next_gen = st->active_gen + 1u;
    uint8_t cnt = (st->data.profile_count <= SD_SAVE_MAX_PROFILES) ? st->data.profile_count : SD_SAVE_MAX_PROFILES;
    uint32_t plen = 20u + (uint32_t)cnt * (uint32_t)sizeof(sd_release_profile);
    if (plen == 0u || plen > SD_SAVE_MAX_PAYLOAD) {
        st->last_status = SD_SAVE_SESSION_ONLY;
        return SD_SAVE_SESSION_ONLY;
    }

    /* 1. Invalidate inactive slot magic first so partial writes never pass validation. */
    uint8_t zero_hdr[8] = {0u};
    if (!st->ops.write_bytes(st->ctx, base, zero_hdr, 8u)) {
        st->last_status = SD_SAVE_SESSION_ONLY;
        return SD_SAVE_SESSION_ONLY;
    }

    /* 2. Stream serialized payload in 256-byte chunks while computing payload CRC32. */
    uint8_t chunk[256];
    uint32_t fill = 0u;
    uint32_t write_off = 0u;
    uint32_t crc = 0xFFFFFFFFu;
    uint8_t phdr[20];
    save_memcpy(phdr, &st->data.global, 16u);
    phdr[16] = cnt;
    phdr[17] = 0u;
    phdr[18] = 0u;
    phdr[19] = 0u;

    for (uint32_t part = 0u; part <= (uint32_t)cnt; part++) {
        const uint8_t *src = (part == 0u) ? phdr : (const uint8_t *)&st->data.profiles[part - 1u];
        uint32_t src_len = (part == 0u) ? 20u : (uint32_t)sizeof(sd_release_profile);
        uint32_t si = 0u;
        while (si < src_len) {
            uint32_t take = src_len - si;
            uint32_t space = (uint32_t)sizeof(chunk) - fill;
            if (take > space) take = space;
            save_memcpy(chunk + fill, src + si, take);
            fill += take;
            si += take;
            if (fill == (uint32_t)sizeof(chunk)) {
                crc = crc32_update(crc, chunk, fill);
                if (!st->ops.write_bytes(st->ctx, base + SD_SAVE_HDR_BYTES + write_off, chunk, fill)) {
                    st->last_status = SD_SAVE_SESSION_ONLY;
                    return SD_SAVE_SESSION_ONLY;
                }
                write_off += fill;
                fill = 0u;
            }
        }
    }
    if (fill > 0u) {
        crc = crc32_update(crc, chunk, fill);
        if (!st->ops.write_bytes(st->ctx, base + SD_SAVE_HDR_BYTES + write_off, chunk, fill)) {
            st->last_status = SD_SAVE_SESSION_ONLY;
            return SD_SAVE_SESSION_ONLY;
        }
    }
    uint32_t pcrc = ~crc;

    /* 3. Assemble final header with header_crc32 and write header. */
    uint8_t hdr[SD_SAVE_HDR_BYTES];
    save_memcpy(hdr, k_save_magic, 8u);
    wr_u16(hdr + 8u, SD_SAVE_VERSION);
    wr_u16(hdr + 10u, 0u);
    wr_u32(hdr + 12u, next_gen);
    wr_u32(hdr + 16u, plen);
    wr_u32(hdr + 20u, pcrc);
    wr_u32(hdr + 24u, sd_save_crc32(hdr, 24u));
    wr_u32(hdr + 28u, 0u);
    if (!st->ops.write_bytes(st->ctx, base, hdr, SD_SAVE_HDR_BYTES)) {
        st->last_status = SD_SAVE_SESSION_ONLY;
        return SD_SAVE_SESSION_ONLY;
    }

    /* 4. Read back committed generation via streaming CRC check before flipping active slot. */
    uint32_t got_gen = 0u;
    uint32_t got_len = 0u;
    if (!validate_gen_slot(st, next_slot, &got_gen, &got_len) ||
        got_gen != next_gen || got_len != plen) {
        st->last_status = SD_SAVE_SESSION_ONLY;
        return SD_SAVE_SESSION_ONLY;
    }

    st->active_slot = next_slot;
    st->active_gen = next_gen;
    st->dirty = false;
    st->last_status = SD_SAVE_OK;
    return SD_SAVE_OK;
}

const sd_release_profile *sd_save_find_profile(const sd_persist_data *data, const uint8_t game_id[16]) {
    if (!data || !game_id) return NULL;
    for (uint8_t i = 0u; i < data->profile_count && i < SD_SAVE_MAX_PROFILES; i++) {
        if (save_memcmp(data->profiles[i].game_id, game_id, 16u) == 0) {
            return &data->profiles[i];
        }
    }
    return NULL;
}

uint8_t sd_save_get_ovr_value(const sd_release_profile *p, uint8_t bit) {
    if (!p) return 0u;
    switch (bit) {
    case SD_OVR_BORDER: return p->ovr_bits1 & 1u;
    case SD_OVR_FAST_TAPE: return (p->ovr_bits1 >> 1) & 1u;
    case SD_OVR_TAPE_SOUND: return (p->ovr_bits1 >> 2) & 1u;
    case SD_OVR_CPU_SPEED: {
        uint8_t v = (p->ovr_bits1 >> 3) & 7u;
        return (v <= 4u) ? v : 0u;
    }
    case SD_OVR_PSG_MODE: return (p->ovr_bits1 >> 6) & 1u;
    case SD_OVR_PSG_STEREO: return (p->ovr_bits1 >> 7) & 1u;
    case SD_OVR_STEREO_MIX: return p->ovr_bits2 & 3u;
    case SD_OVR_MODEL: return (p->ovr_bits2 >> 2) & 3u;
    default: return 0u;
    }
}

void sd_save_set_ovr_value(sd_release_profile *p, uint8_t bit, bool enabled, uint8_t val) {
    if (!p) return;
    if (enabled) {
        p->ovr_mask |= bit;
    } else {
        p->ovr_mask &= (uint8_t)~bit;
        val = 0u;
    }
    switch (bit) {
    case SD_OVR_BORDER:
        p->ovr_bits1 = (uint8_t)((p->ovr_bits1 & ~0x01u) | (val & 1u));
        break;
    case SD_OVR_FAST_TAPE:
        p->ovr_bits1 = (uint8_t)((p->ovr_bits1 & ~0x02u) | ((val & 1u) << 1));
        break;
    case SD_OVR_TAPE_SOUND:
        p->ovr_bits1 = (uint8_t)((p->ovr_bits1 & ~0x04u) | ((val & 1u) << 2));
        break;
    case SD_OVR_CPU_SPEED:
        if (val > 4u) val = 0u;
        p->ovr_bits1 = (uint8_t)((p->ovr_bits1 & ~0x38u) | ((val & 7u) << 3));
        break;
    case SD_OVR_PSG_MODE:
        p->ovr_bits1 = (uint8_t)((p->ovr_bits1 & ~0x40u) | ((val & 1u) << 6));
        break;
    case SD_OVR_PSG_STEREO:
        p->ovr_bits1 = (uint8_t)((p->ovr_bits1 & ~0x80u) | ((val & 1u) << 7));
        break;
    case SD_OVR_STEREO_MIX:
        p->ovr_bits2 = (uint8_t)((p->ovr_bits2 & ~0x03u) | (val & 3u));
        break;
    case SD_OVR_MODEL:
        p->ovr_bits2 = (uint8_t)((p->ovr_bits2 & ~0x0Cu) | ((val & 3u) << 2));
        break;
    default:
        break;
    }
}

bool sd_save_get_audio_fx_ovr(const sd_release_profile *p, uint8_t *out_val) {
    if (out_val) *out_val = 0u;
    if (!p) return false;
    uint8_t enc = (p->ovr_bits2 >> 4) & 0x0Fu;
    if (enc == 0u || enc > SD_AUDIO_FX_COUNT) return false;
    if (out_val) *out_val = (uint8_t)(enc - 1u);
    return true;
}

void sd_save_set_audio_fx_ovr(sd_release_profile *p, bool enabled, uint8_t val) {
    if (!p) return;
    if (!enabled || val >= SD_AUDIO_FX_COUNT) {
        p->ovr_bits2 &= (uint8_t)~0xF0u;
        return;
    }
    p->ovr_bits2 = (uint8_t)((p->ovr_bits2 & ~0xF0u) | (((val + 1u) & 0x0Fu) << 4));
}

bool sd_save_profile_has_overrides(const sd_release_profile *p) {
    if (!p) return false;
    return (p->ovr_mask != 0u) || (((p->ovr_bits2 >> 4) & 0x0Fu) != 0u);
}

sd_global_settings sd_save_resolve_settings(const sd_persist_data *data, const uint8_t game_id[16],
                                            uint8_t *out_model_override) {
    sd_global_settings eff;
    save_memset(&eff, 0u, (uint32_t)sizeof(eff));
    if (out_model_override) *out_model_override = 0u;
    if (!data) return eff;
    eff = data->global;
    if (eff.audio_fx >= SD_AUDIO_FX_COUNT) eff.audio_fx = 0u;
    if (eff.audio_fx_level >= SD_AUDIO_FX_LVL_COUNT) eff.audio_fx_level = SD_AUDIO_FX_LVL_NORMAL;
    eff.ula_plus &= 1u;
    if (eff.video_fx >= SD_VIDEO_FX_COUNT) eff.video_fx = 0u;
    if (eff.vkb_shortcut > SD_VKB_OFF) eff.vkb_shortcut = 0u;
    if (eff.wheel_shortcut > SD_WHEEL_BUTTON_ONLY) eff.wheel_shortcut = 0u;
    const sd_release_profile *p = sd_save_find_profile(data, game_id);
    if (!p) return eff;
    if (p->ovr_mask & SD_OVR_BORDER) eff.border_mode = sd_save_get_ovr_value(p, SD_OVR_BORDER);
    if (p->ovr_mask & SD_OVR_FAST_TAPE) eff.fast_tape = sd_save_get_ovr_value(p, SD_OVR_FAST_TAPE);
    if (p->ovr_mask & SD_OVR_TAPE_SOUND) eff.tape_sound = sd_save_get_ovr_value(p, SD_OVR_TAPE_SOUND);
    if (p->ovr_mask & SD_OVR_CPU_SPEED) eff.cpu_speed = sd_save_get_ovr_value(p, SD_OVR_CPU_SPEED);
    if (p->ovr_mask & SD_OVR_PSG_MODE) eff.psg_mode = sd_save_get_ovr_value(p, SD_OVR_PSG_MODE);
    if (p->ovr_mask & SD_OVR_PSG_STEREO) eff.psg_stereo = sd_save_get_ovr_value(p, SD_OVR_PSG_STEREO);
    if (p->ovr_mask & SD_OVR_STEREO_MIX) eff.stereo_mix = sd_save_get_ovr_value(p, SD_OVR_STEREO_MIX);
    uint8_t fx_val = 0u;
    if (sd_save_get_audio_fx_ovr(p, &fx_val)) {
        eff.audio_fx = fx_val;
    }
    if (out_model_override && (p->ovr_mask & SD_OVR_MODEL)) {
        *out_model_override = sd_save_get_ovr_value(p, SD_OVR_MODEL);
    }
    return eff;
}

sd_release_profile *sd_save_find_or_create_profile(sd_persist_data *data, const uint8_t game_id[16]) {
    if (!data || !game_id) return NULL;
    for (uint8_t i = 0u; i < data->profile_count && i < SD_SAVE_MAX_PROFILES; i++) {
        if (save_memcmp(data->profiles[i].game_id, game_id, 16u) == 0) {
            return &data->profiles[i];
        }
    }
    uint8_t idx = data->profile_count;
    if (idx >= SD_SAVE_MAX_PROFILES) {
        for (uint8_t i = 1u; i < SD_SAVE_MAX_PROFILES; i++) {
            data->profiles[i - 1u] = data->profiles[i];
        }
        idx = SD_SAVE_MAX_PROFILES - 1u;
    } else {
        data->profile_count++;
    }
    sd_release_profile *p = &data->profiles[idx];
    save_memset(p, 0u, (uint32_t)sizeof(*p));
    save_memcpy(p->game_id, game_id, 16u);
    p->preset_id = data->global.default_preset;
    sd_save_fill_preset(p->preset_id, p->bindings, p->actions);
    return p;
}
