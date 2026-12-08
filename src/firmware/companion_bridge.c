/* SPDX-License-Identifier: MIT
 * RV32 0x7000_0000 / 0x6000_0000 / 0x3000_00F4 MMIO bridge for persistent SpectrumDeck companion UI.
 */
#include "companion_bridge.h"
#include "sd_shell.h"

#include <stddef.h>
#include <stdint.h>

#define SD_GFX_MMIO_BASE      0x70000000u
#define SD_GFX_RING_OFF       0x00001000u
#define SD_GFX_PAL_OFF        0x00002000u

#define SD_IO_PORTS_BASE      0x30000000u
#define SD_IO_KB_ON_OFF       0x000000E0u
#define SD_IO_INPUT_CTL_OFF   0x000000F4u
#define SD_IO_KEYB_0_OFF      0x00000100u

#define SD_TRANS_MS_ADDR      0x5000022Cu
#define SD_SAVE_BRAM_ADDR     0x60000000u
#define SD_SAVE_BRAM_SIZE     16384u
#define SD_SAVE_BRAM_STAT_ADDR 0x60004000u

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

static uint32_t rv32_now_ms(void *ctx) {
    (void)ctx;
    return *(volatile uint32_t *)(uintptr_t)SD_TRANS_MS_ADDR;
}

static bool rv32_save_is_ready(void *ctx) {
    (void)ctx;
    uint32_t st = *(volatile uint32_t *)(uintptr_t)SD_SAVE_BRAM_STAT_ADDR;
    return (st & 3u) == 3u;
}

static bool rv32_save_read(void *ctx, uint32_t off, uint8_t *dst, uint32_t len) {
    (void)ctx;
    if (!dst || off > SD_SAVE_BRAM_SIZE || len > (SD_SAVE_BRAM_SIZE - off)) {
        return false;
    }
    uint32_t cached_word_addr = 0xFFFFFFFFu;
    uint32_t cached_word = 0u;
    for (uint32_t i = 0u; i < len; i++) {
        uint32_t addr = off + i;
        uint32_t word_addr = addr & ~3u;
        if (word_addr != cached_word_addr) {
            cached_word_addr = word_addr;
            cached_word = *(volatile uint32_t *)(uintptr_t)(SD_SAVE_BRAM_ADDR + word_addr);
        }
        dst[i] = (uint8_t)((cached_word >> ((addr & 3u) * 8u)) & 0xFFu);
    }
    return true;
}

static bool rv32_save_write(void *ctx, uint32_t off, const uint8_t *src, uint32_t len) {
    (void)ctx;
    if (!src || off > SD_SAVE_BRAM_SIZE || len > (SD_SAVE_BRAM_SIZE - off)) {
        return false;
    }
    for (uint32_t i = 0u; i < len; i++) {
        *(volatile uint8_t *)(uintptr_t)(SD_SAVE_BRAM_ADDR + off + i) = src[i];
    }
    return true;
}

int sd_fw_init_companion(void) {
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
    plat.save_ops.read_bytes = rv32_save_read;
    plat.save_ops.write_bytes = rv32_save_write;
    plat.save_ops.is_ready = rv32_save_is_ready;
    plat.save_ctx = NULL;
    plat.now_ms = rv32_now_ms;

    if (!sd_shell_init(&g_companion_shell, &k_ops, NULL, &plat, 0u)) {
        return 0;
    }
    return 1;
}

void sd_fw_get_global_settings(sd_fw_settings *out) {
    if (!out) return;
    const sd_global_settings g = sd_shell_effective_settings(&g_companion_shell, NULL);
    out->border_mode = g.border_mode;
    out->fast_tape = g.fast_tape;
    out->tape_sound = g.tape_sound;
    out->psg_mode = g.psg_mode;
    out->psg_stereo = g.psg_stereo;
    out->stereo_mix = g.stereo_mix;
    out->cpu_speed = g.cpu_speed;
    out->audio_fx = g.audio_fx;
    out->audio_fx_level = g.audio_fx_level;
    out->ula_plus = g.ula_plus & 1u;
    out->video_fx = g.video_fx & 15u;
}

void sd_fw_set_loading_stage(const char *stage) {
    sd_shell_set_loading_stage(&g_companion_shell, stage);
}

void sd_fw_fail_launch(const char *reason, const char *hint, int can_retry) {
    sd_shell_fail_launch(&g_companion_shell, reason, hint, can_retry != 0);
}

void sd_fw_notify_launched(int has_autokey, int is_48k) {
    sd_shell_finish_launch(&g_companion_shell, has_autokey != 0, is_48k != 0, rv32_now_ms(NULL));
}

void sd_fw_step(unsigned int pad_now, unsigned int now_ms, sd_fw_step_result *res) {
    if (res) {
        res->launch_requested = 0;
        res->launch_plan.launch_game = 0;
        res->launch_plan.slot_id = 0u;
        res->launch_plan.ioctl_index = 0u;
        res->launch_plan.model = 2u;
        res->launch_plan.format = 0u;
        res->launch_plan.bytes = 0u;
        res->apply_settings = 0;
        res->stop_to_library = 0;
        res->send_fkey = 0u;
        res->savestate_op = 0u;
        res->tape_swap_requested = 0;
        res->swap_ioctl_index = 0u;
        res->swap_bytes = 0u;
    }

    sd_guest_input_out guest_out;
    bool launch_req = sd_shell_step_live(&g_companion_shell, (uint32_t)pad_now, (uint32_t)now_ms, &guest_out);

    for (uint32_t row = 0u; row < 8u; row++) {
        *(volatile uint32_t *)(uintptr_t)(SD_IO_PORTS_BASE + SD_IO_KEYB_0_OFF + (row * 4u)) =
            (uint32_t)guest_out.key_rows[row];
    }
    uint32_t input_ctl = 1u | (((uint32_t)guest_out.kempston_bits & 0x3Fu) << 8);
    *(volatile uint32_t *)(uintptr_t)(SD_IO_PORTS_BASE + SD_IO_INPUT_CTL_OFF) = input_ctl;
    *(volatile uint32_t *)(uintptr_t)(SD_IO_PORTS_BASE + SD_IO_KB_ON_OFF) =
        guest_out.inject_vkb_rows ? 2u : 0u;

    if (res) {
        res->launch_requested = launch_req ? 1 : 0;
        if (launch_req) {
            res->launch_plan.launch_game = g_companion_shell.launch_game ? 1 : 0;
            res->launch_plan.slot_id = (unsigned int)g_companion_shell.launch_slot;
            res->launch_plan.ioctl_index = (unsigned int)g_companion_shell.launch_ioctl_index;
            res->launch_plan.model = (unsigned int)g_companion_shell.launch_model;
            res->launch_plan.format = (unsigned int)g_companion_shell.launch_format;
            res->launch_plan.bytes = (unsigned int)g_companion_shell.launch_bytes;
        }
        if (g_companion_shell.pending_settings_apply) {
            res->apply_settings = 1;
            g_companion_shell.pending_settings_apply = false;
        }
        if (g_companion_shell.pending_stop_to_library) {
            res->stop_to_library = 1;
            g_companion_shell.pending_stop_to_library = false;
        }
        if (g_companion_shell.pending_fkey != 0u) {
            res->send_fkey = (unsigned int)g_companion_shell.pending_fkey;
            g_companion_shell.pending_fkey = 0u;
        }
        if (g_companion_shell.pending_savestate_op != 0u) {
            res->savestate_op = (unsigned char)g_companion_shell.pending_savestate_op;
            g_companion_shell.pending_savestate_op = 0u;
        }
        if (g_companion_shell.pending_tape_swap) {
            res->tape_swap_requested = 1;
            res->swap_ioctl_index = (unsigned int)g_companion_shell.swap_ioctl_index;
            res->swap_bytes = (unsigned int)g_companion_shell.swap_bytes;
            g_companion_shell.pending_tape_swap = false;
        }
    }
}

void sd_fw_get_active_game_id(unsigned char out[16]) {
    if (!out) return;
    memcpy(out, g_companion_shell.active_game_id, 16u);
}

void sd_fw_notify_savestate(unsigned int op, int ok) {
    sd_shell_notify_savestate(&g_companion_shell, (uint8_t)op, ok != 0);
}

void sd_fw_notify_tape_swap(int ok) {
    sd_shell_notify_tape_swap(&g_companion_shell, ok != 0);
}

void sd_fw_stop_to_library(void) {
    sd_shell_stop_to_library(&g_companion_shell);
}
