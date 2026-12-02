/* SPDX-License-Identifier: MIT
 * RV32 0x7000_0000 MMIO bridge and freestanding libc helpers for SpectrumDeck companion UI.
 */
#include "companion_bridge.h"
#include "sd_shell.h"

#include <stddef.h>
#include <stdint.h>

#define SD_GFX_MMIO_BASE 0x70000000u
#define SD_GFX_RING_OFF  0x00001000u
#define SD_GFX_PAL_OFF   0x00002000u

static sd_shell g_companion_shell;

void *memcpy(void *dest, const void *src, size_t len) {
    unsigned char *d = (unsigned char *)dest;
    const unsigned char *s = (const unsigned char *)src;
    while (len-- > 0u) {
        *d++ = *s++;
    }
    return dest;
}

static uint32_t rv32_gfx_reg_read(void *ctx, uint32_t byte_off) {
    (void)ctx;
    return *(volatile uint32_t *)(uintptr_t)(SD_GFX_MMIO_BASE + byte_off);
}

static void rv32_gfx_reg_write(void *ctx, uint32_t byte_off, uint32_t val) {
    (void)ctx;
    *(volatile uint32_t *)(uintptr_t)(SD_GFX_MMIO_BASE + byte_off) = val;
}

static void rv32_gfx_ring_write(void *ctx, uint32_t word_off, uint32_t val) {
    (void)ctx;
    *(volatile uint32_t *)(uintptr_t)(SD_GFX_MMIO_BASE + SD_GFX_RING_OFF + (word_off * 4u)) = val;
}

static void rv32_gfx_pal_write(void *ctx, uint32_t idx, uint32_t rgb24) {
    (void)ctx;
    *(volatile uint32_t *)(uintptr_t)(SD_GFX_MMIO_BASE + SD_GFX_PAL_OFF + ((idx & 0xFFu) * 4u)) = rgb24;
}

static bool rv32_slot_read(void *ctx, uint16_t slot, uint32_t offset, void *out, uint32_t len) {
    (void)ctx;
    return fw_slot_read((unsigned int)slot, (unsigned int)offset, (unsigned char *)out, (unsigned int)len) != 0;
}

static uint32_t rv32_read_pad(void *ctx) {
    (void)ctx;
    return (uint32_t)fw_read_joypad();
}

static bool rv32_check_boot_rom(void *ctx) {
    (void)ctx;
    return fw_check_boot_rom() != 0;
}

static int rv32_open_release_slot(void *ctx, uint16_t slot_id, const char *rel_path) {
    (void)ctx;
    return fw_open_release_slot((unsigned int)slot_id, rel_path);
}

int sd_fw_run_companion(int rom_present, sd_fw_launch_plan *plan) {
    (void)rom_present;
    if (plan) {
        plan->launch_game = 0;
        plan->slot_id = 0u;
        plan->ioctl_index = 0u;
        plan->model = 2u;
        plan->format = 0u;
        plan->bytes = 0u;
    }
    static const sd_gfx_ops k_ops = {
        rv32_gfx_reg_read,
        rv32_gfx_reg_write,
        rv32_gfx_ring_write,
        rv32_gfx_pal_write
    };
    sd_shell_platform plat;
    plat.slot_read = rv32_slot_read;
    plat.slot_ctx = NULL;
    plat.read_pad = rv32_read_pad;
    plat.check_boot_rom = rv32_check_boot_rom;
    plat.yield_tick = NULL;
    plat.fallback_font_8x8 = fw_get_fallback_charfont();
    plat.open_release_slot = rv32_open_release_slot;

    if (!sd_shell_init(&g_companion_shell, &k_ops, NULL, &plat, 0u)) {
        return 0;
    }
    while (!sd_shell_poll_step(&g_companion_shell)) {
    }
    if (plan) {
        plan->launch_game = g_companion_shell.launch_game ? 1 : 0;
        plan->slot_id = (unsigned int)g_companion_shell.launch_slot;
        plan->ioctl_index = (unsigned int)g_companion_shell.launch_ioctl_index;
        plan->model = (unsigned int)g_companion_shell.launch_model;
        plan->format = (unsigned int)g_companion_shell.launch_format;
        plan->bytes = (unsigned int)g_companion_shell.launch_bytes;
    }
    return 1;
}
