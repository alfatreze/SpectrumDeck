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

/* Implemented in main.c without <stdint.h> collision */
int fw_slot_read(unsigned int slot, unsigned int offset, unsigned char *out, unsigned int len);
unsigned int fw_read_joypad(void);
int fw_check_boot_rom(void);
int fw_open_release_slot(unsigned int slot_id, const char *rel_path);
const unsigned char *fw_get_fallback_charfont(void);

/* Implemented in companion_bridge.c */
int sd_fw_run_companion(int rom_present, sd_fw_launch_plan *plan);

#endif
