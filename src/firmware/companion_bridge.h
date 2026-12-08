/* SPDX-License-Identifier: MIT
 * C bridge between legacy main.c supervisor types and standard-C99 companion modules.
 */
#ifndef SPECTRUMDECK_COMPANION_BRIDGE_H
#define SPECTRUMDECK_COMPANION_BRIDGE_H

typedef struct {
    int launch_game;
    unsigned int slot_id;
    unsigned int ioctl_index;
    unsigned int model;
    unsigned int format;
    unsigned int bytes;
} sd_fw_launch_plan;

typedef struct {
    unsigned char border_mode;
    unsigned char fast_tape;
    unsigned char tape_sound;
    unsigned char psg_mode;
    unsigned char psg_stereo;
    unsigned char stereo_mix;
    unsigned char cpu_speed;
    unsigned char audio_fx;
    unsigned char audio_fx_level;
    unsigned char ula_plus;
    unsigned char video_fx;
} sd_fw_settings;

typedef struct {
    int launch_requested;
    sd_fw_launch_plan launch_plan;
    int apply_settings;
    int stop_to_library;
    unsigned int send_fkey;
    unsigned char savestate_op;
    int tape_swap_requested;
    unsigned int swap_ioctl_index;
    unsigned int swap_bytes;
} sd_fw_step_result;

/* Implemented in main.c without <stdint.h> collision */
int fw_slot_read(unsigned int slot, unsigned int offset, unsigned char *out, unsigned int len);
unsigned int fw_read_joypad(void);
int fw_check_boot_rom(void);
int fw_open_release_slot(unsigned int slot_id, const char *rel_path);
const unsigned char *fw_get_fallback_charfont(void);

/* Implemented in companion_bridge.c */
int sd_fw_init_companion(void);
void sd_fw_get_global_settings(sd_fw_settings *out);
void sd_fw_set_loading_stage(const char *stage);
void sd_fw_fail_launch(const char *reason, const char *hint, int can_retry);
void sd_fw_notify_launched(int has_autokey, int is_48k);
void sd_fw_step(unsigned int pad_now, unsigned int now_ms, sd_fw_step_result *res);
void sd_fw_get_active_game_id(unsigned char out[16]);
void sd_fw_notify_savestate(unsigned int op, int ok);
void sd_fw_notify_tape_swap(int ok);
void sd_fw_stop_to_library(void);

#endif
