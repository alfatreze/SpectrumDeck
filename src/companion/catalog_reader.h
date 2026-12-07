#ifndef SPECTRUMDECK_CATALOG_READER_H
#define SPECTRUMDECK_CATALOG_READER_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* Exact positioned reads from one immutable publication generation.
 * Backend requests never exceed 256 bytes. No heap or catalog-sized arrays.
 * APF file transport is an adapter to this interface, not implemented here. */
typedef bool (*sd_catalog_read_fn)(void *, uint32_t, void *, uint32_t);
typedef enum { SD_CAT_OK, SD_CAT_IO, SD_CAT_INVALID, SD_CAT_RANGE, SD_CAT_CHANGED, SD_CAT_PENDING, SD_CAT_CANCELED } sd_catalog_result;
/* Polling backend: OK copies exactly n bytes now; PENDING retains
 * the same offset/length request, not the temporary out pointer. Any other
 * result is an I/O failure. Caller owns transport timeout, cancel and drain. */
typedef sd_catalog_result (*sd_catalog_poll_read_fn)(void *, uint32_t, void *, uint32_t);
typedef struct {
    uint8_t kind;
    uint8_t behavior;
    uint8_t code;
    uint8_t flags;
} sd_ctl_bind;

typedef struct {
    uint8_t code;
    uint8_t flags;
    uint8_t hold_10ms;
    uint8_t gap_10ms;
} sd_ctl_macro_step;

typedef struct {
    sd_ctl_bind bind;
    char label[8];
} sd_ctl_radial_slot;

typedef struct {
    char name[12];
    sd_ctl_bind bindings[10];
} sd_ctl_scheme;

typedef struct {
    uint32_t game_index;
    uint8_t scheme_count;
    uint8_t default_scheme;
    uint8_t radial_count;
    uint8_t macro_len;
    sd_ctl_scheme schemes[2];
    sd_ctl_bind layer_binds[4];
    sd_ctl_macro_step macro[4];
    sd_ctl_radial_slot radial[8];
} sd_ctl_entry;

typedef struct {
    sd_catalog_read_fn read;
    void *context;
    uint32_t file_bytes, generation, games, releases;
    uint32_t game_offset, release_offset, string_offset, string_bytes;
    uint16_t game_stride, release_stride, minor;
    bool has_nav;
    bool has_ctl;
    uint32_t ctl_offset, ctl_count;
    uint16_t ctl_stride;
    uint32_t az_jump[27], collection_names[32];
    uint8_t header[64];
    bool valid;
} sd_catalog;
typedef struct {
    uint8_t id[16];
    char title[256];
    uint32_t first_release, collection_mask, art_offset, art_bytes;
    uint32_t details_offset, details_bytes;
    uint16_t releases, default_release;
} sd_catalog_game;
typedef struct {
    uint8_t sha256[32];
    char path[256];
    uint32_t bytes, label_offset;
    uint16_t format, model;
} sd_catalog_release;
#define SD_CATALOG_PAGE_ROWS 5
typedef struct {
    sd_catalog_game rows[SD_CATALOG_PAGE_ROWS];
    uint32_t first;
    uint8_t count;
} sd_catalog_page;
typedef struct {
    sd_catalog_page page;
    uint8_t header[64];
    bool valid;
} sd_catalog_page_cache;

/* One step performs at most read_budget callback reads. Callback itself must
 * return promptly; asynchronous APF transport/deadlines remain backend work. */
typedef struct {
    sd_catalog *catalog;
    sd_catalog_poll_read_fn poll_read;
    uint32_t offset, crc, record, next_release;
    uint8_t phase;
    sd_catalog_result result;
} sd_catalog_mount;
void sd_catalog_mount_begin(sd_catalog_mount *, sd_catalog *, sd_catalog_read_fn, void *, uint32_t);
/* Synchronous accessors require a synchronous backend; deferred access uses
 * the explicit continuation operations below. */
void sd_catalog_mount_begin_async(sd_catalog_mount *, sd_catalog *, sd_catalog_poll_read_fn, void *, uint32_t);
sd_catalog_result sd_catalog_mount_step(sd_catalog_mount *, uint32_t read_budget);
void sd_catalog_mount_cancel(sd_catalog_mount *);

/* Bounded deferred string continuation. Caller-owned catalog/output/state
 * outlive the operation. Partial output is unpublished until OK; errors and
 * cancel clear it. Transport owns pending request deadlines and drain. */
typedef struct {
    sd_catalog *catalog;
    sd_catalog_poll_read_fn poll_read;
    void *context;
    char *out;
    uint32_t capacity, relative, maximum, position, length;
    uint32_t codepoint, minimum, remaining;
    uint32_t file_bytes, string_offset, string_bytes;
    uint8_t header[64], phase;
    sd_catalog_result result;
} sd_catalog_string_read;
void sd_catalog_string_begin(sd_catalog_string_read *, sd_catalog *, sd_catalog_poll_read_fn,
                             uint32_t relative, uint32_t maximum, char *, uint32_t capacity);
sd_catalog_result sd_catalog_string_step(sd_catalog_string_read *, uint32_t read_budget);
void sd_catalog_string_cancel(sd_catalog_string_read *);

/* Deferred release read. Partial output is unpublished until OK and cleared
 * on error/cancel. One step makes at most read_budget backend calls; caller
 * owns outstanding APF requests, deadline and drain before starting another. */
typedef struct {
    sd_catalog *catalog;
    sd_catalog_poll_read_fn poll_read;
    void *context;
    sd_catalog_release *out;
    sd_catalog_string_read string;
    uint32_t index, file_bytes, release_offset, releases, string_offset, string_bytes;
    uint16_t release_stride;
    uint8_t header[64], record[80], phase;
    sd_catalog_result result;
} sd_catalog_release_read;
void sd_catalog_release_begin(sd_catalog_release_read *, sd_catalog *, sd_catalog_poll_read_fn,
                              uint32_t index, sd_catalog_release *);
sd_catalog_result sd_catalog_release_step(sd_catalog_release_read *, uint32_t read_budget);
void sd_catalog_release_cancel(sd_catalog_release_read *);

/* Deferred five-row page. Caller publishes rows only after OK; count stays
 * zero while pending. Errors/cancel clear output. No catalog-sized storage. */
typedef struct {
    sd_catalog *catalog;
    sd_catalog snapshot;
    sd_catalog_poll_read_fn poll_read;
    sd_catalog_page *out;
    sd_catalog_string_read string;
    uint32_t first, row, total;
    uint8_t record[64], phase;
    sd_catalog_result result;
} sd_catalog_page_read;
void sd_catalog_page_begin(sd_catalog_page_read *, sd_catalog *, sd_catalog_poll_read_fn,
                           uint32_t first, sd_catalog_page *);
sd_catalog_result sd_catalog_page_step(sd_catalog_page_read *, uint32_t read_budget);
void sd_catalog_page_cancel(sd_catalog_page_read *);

/* One caller owns cache/state/output until terminal. Output must be distinct
 * from cache.page. Hits poll the publication header before returning rows;
 * misses run the bounded page continuation. Cancel/error invalidate cache. */
typedef struct {
    sd_catalog_page_read page;
    sd_catalog_page_cache *cache;
    bool hit;
    sd_catalog_result result;
} sd_catalog_cached_page_read;
void sd_catalog_cached_page_begin(sd_catalog_cached_page_read *, sd_catalog *, sd_catalog_poll_read_fn,
                                  sd_catalog_page_cache *, uint32_t first, sd_catalog_page *);
sd_catalog_result sd_catalog_cached_page_step(sd_catalog_cached_page_read *, uint32_t read_budget);
void sd_catalog_cached_page_cancel(sd_catalog_cached_page_read *);

sd_catalog_result sd_catalog_open(sd_catalog *, sd_catalog_read_fn, void *, uint32_t);
sd_catalog_result sd_catalog_get_page(sd_catalog *, uint32_t, sd_catalog_page *);
sd_catalog_result sd_catalog_get_release(sd_catalog *, uint32_t, sd_catalog_release *);
sd_catalog_result sd_catalog_find_controls(sd_catalog *, uint32_t, sd_ctl_entry *);
void sd_catalog_cache_clear(sd_catalog_page_cache *);
sd_catalog_result sd_catalog_cached_page(sd_catalog *, sd_catalog_page_cache *, uint32_t, sd_catalog_page *);
#endif
