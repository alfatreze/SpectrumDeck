/* SPDX-License-Identifier: MIT
 * Zero-allocation dual-generation A/B CRC32 persistence engine over 16 KiB BRAM.
 */
#ifndef SPECTRUMDECK_SD_SAVE_STORE_H
#define SPECTRUMDECK_SD_SAVE_STORE_H

#include <stdbool.h>
#include <stdint.h>

enum {
    SD_SAVE_TOTAL_BYTES = 16384u,
    SD_SAVE_GEN_BYTES = 8192u,
    SD_SAVE_HDR_BYTES = 32u,
    SD_SAVE_MAX_PAYLOAD = SD_SAVE_GEN_BYTES - SD_SAVE_HDR_BYTES,
    SD_SAVE_VERSION = 1u,
    SD_SAVE_MAX_PROFILES = 24u,
    SD_SAVE_MAX_BUTTONS = 10u,
    SD_SAVE_MAX_ACTIONS = 4u
};

enum {
    SD_BIND_NONE = 0u,
    SD_BIND_ZX_KEY = 1u,
    SD_BIND_KEMPSTON = 2u,
    SD_BIND_LAYER = 3u,
    SD_BIND_RADIAL = 4u,
    SD_BIND_MACRO = 5u,
    SD_BIND_VKB = 6u
};

enum {
    SD_BEHAV_HOLD = 0u,
    SD_BEHAV_PULSE = 1u,
    SD_BEHAV_TOGGLE = 2u
};

enum {
    SD_BIND_FLAG_CAPS = 1u << 0,
    SD_BIND_FLAG_SYM = 1u << 1
};

enum {
    SD_PRESET_KEMPSTON = 0u,
    SD_PRESET_SINCLAIR_1 = 1u,
    SD_PRESET_SINCLAIR_2 = 2u,
    SD_PRESET_CURSOR = 3u,
    SD_PRESET_QAOP_SPACE = 4u,
    SD_PRESET_CUSTOM = 5u
};

enum {
    SD_ESC_START_HOLD_500 = 0u,
    SD_ESC_START_SELECT_300 = 0u,
    SD_ESC_START_SELECT_ONLY = 1u,
    SD_ESC_SELECT_600 = 1u,
    SD_ESC_L_START_300 = 2u,
    SD_AUDIO_FX_COUNT = 14u,
    SD_VIDEO_FX_COUNT = 16u
};

enum {
    SD_AUDIO_FX_LVL_NORMAL = 0u,
    SD_AUDIO_FX_LVL_BOOST  = 1u,
    SD_AUDIO_FX_LVL_ULTRA  = 2u,
    SD_AUDIO_FX_LVL_COUNT  = 3u
};

enum {
    SD_VKB_SELECT_HOLD = 0u,
    SD_VKB_L_SELECT = 1u,
    SD_VKB_OFF = 2u
};

enum {
    SD_WHEEL_L_R = 0u,
    SD_WHEEL_R_SELECT = 1u,
    SD_WHEEL_BUTTON_ONLY = 2u
};

typedef enum {
    SD_SAVE_OK = 0,
    SD_SAVE_DEFAULTED = 1,
    SD_SAVE_RECOVERED_PREV = 2,
    SD_SAVE_SESSION_ONLY = 3
} sd_save_status;

typedef struct {
    uint8_t escape_mode;
    uint8_t border_mode;
    uint8_t fast_tape;
    uint8_t tape_sound;
    uint8_t psg_mode;
    uint8_t psg_stereo;
    uint8_t stereo_mix;
    uint8_t cpu_speed;
    uint8_t default_preset;
    uint8_t audio_fx;
    uint8_t ula_plus;
    uint8_t video_fx;
    uint8_t vkb_shortcut;
    uint8_t wheel_shortcut;
    uint8_t audio_fx_level;
    uint8_t reserved[1];
} sd_global_settings;

typedef struct {
    uint8_t kind;
    uint8_t behavior;
    uint8_t code;
    uint8_t flags;
} sd_btn_binding;

typedef struct {
    sd_btn_binding bind;
    char label[12];
} sd_quick_action;

enum {
    SD_OVR_BORDER = 1u << 0,
    SD_OVR_FAST_TAPE = 1u << 1,
    SD_OVR_TAPE_SOUND = 1u << 2,
    SD_OVR_CPU_SPEED = 1u << 3,
    SD_OVR_PSG_MODE = 1u << 4,
    SD_OVR_PSG_STEREO = 1u << 5,
    SD_OVR_STEREO_MIX = 1u << 6,
    SD_OVR_MODEL = 1u << 7
};

typedef struct {
    uint8_t game_id[16];
    uint8_t preset_id;
    uint8_t ovr_mask;
    uint8_t ovr_bits1;
    uint8_t ovr_bits2;
    sd_btn_binding bindings[SD_SAVE_MAX_BUTTONS];
    sd_quick_action actions[SD_SAVE_MAX_ACTIONS];
} sd_release_profile;

typedef struct {
    sd_global_settings global;
    uint8_t profile_count;
    uint8_t pad[3];
    sd_release_profile profiles[SD_SAVE_MAX_PROFILES];
} sd_persist_data;

typedef struct {
    bool (*read_bytes)(void *ctx, uint32_t off, uint8_t *dst, uint32_t len);
    bool (*write_bytes)(void *ctx, uint32_t off, const uint8_t *src, uint32_t len);
    bool (*is_ready)(void *ctx);
} sd_save_ops;

typedef struct {
    sd_save_ops ops;
    void *ctx;
    sd_persist_data data;
    uint32_t active_gen;
    uint8_t active_slot; /* 0 = Gen A (0x0000), 1 = Gen B (0x2000) */
    bool dirty;
    sd_save_status last_status;
} sd_save_store;

uint32_t sd_save_crc32(const uint8_t *data, uint32_t len);
void sd_save_defaults(sd_persist_data *data);
void sd_save_fill_preset(uint8_t preset_id, sd_btn_binding out_bindings[SD_SAVE_MAX_BUTTONS],
                         sd_quick_action out_actions[SD_SAVE_MAX_ACTIONS]);
sd_save_status sd_save_load(sd_save_store *st, const sd_save_ops *ops, void *ctx);
sd_save_status sd_save_commit(sd_save_store *st);
const sd_release_profile *sd_save_find_profile(const sd_persist_data *data, const uint8_t game_id[16]);
sd_release_profile *sd_save_find_or_create_profile(sd_persist_data *data, const uint8_t game_id[16]);
uint8_t sd_save_get_ovr_value(const sd_release_profile *p, uint8_t bit);
void sd_save_set_ovr_value(sd_release_profile *p, uint8_t bit, bool enabled, uint8_t val);
bool sd_save_get_audio_fx_ovr(const sd_release_profile *p, uint8_t *out_val);
void sd_save_set_audio_fx_ovr(sd_release_profile *p, bool enabled, uint8_t val);
bool sd_save_profile_has_overrides(const sd_release_profile *p);
sd_global_settings sd_save_resolve_settings(const sd_persist_data *data, const uint8_t game_id[16],
                                            uint8_t *out_model_override);

#endif
