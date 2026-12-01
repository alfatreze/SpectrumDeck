/* SPDX-License-Identifier: MIT
 * C bridge between legacy main.c supervisor types and standard-C99 companion modules.
 */
#ifndef SPECTRUMDECK_COMPANION_BRIDGE_H
#define SPECTRUMDECK_COMPANION_BRIDGE_H

/* Implemented in main.c without <stdint.h> collision */
int fw_slot_read(unsigned int slot, unsigned int offset, unsigned char *out, unsigned int len);
unsigned int fw_read_joypad(void);
int fw_check_boot_rom(void);
const unsigned char *fw_get_fallback_charfont(void);

/* Implemented in companion_bridge.c */
int sd_fw_run_companion(int rom_present);

#endif
