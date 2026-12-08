/* SPDX-License-Identifier: MIT
 * Single-owner controller arbitration, preset binding, Quick Action / VKB merge,
 * and headless tape autokey state machine for SpectrumDeck M4.
 */
#ifndef SPECTRUMDECK_SD_INPUT_ROUTER_H
#define SPECTRUMDECK_SD_INPUT_ROUTER_H

#include "catalog_reader.h"
#include "sd_save_store.h"

#include <stdbool.h>
#include <stdint.h>

enum {
    SD_ZX_KEY_COUNT = 40u,
    SD_PULSE_DEFAULT_MS = 100u,
    SD_PULSE_SLOTS = SD_SAVE_MAX_BUTTONS + SD_SAVE_MAX_ACTIONS
};

typedef enum {
    SD_OWNER_UI = 0,
    SD_OWNER_GUEST = 1,
    SD_OWNER_ACTIONS = 2,
    SD_OWNER_CAPTURE = 3
} sd_input_owner;

typedef struct {
    uint8_t key_rows[8];    /* Active-low 5-bit ZX keyboard rows (0xFF = idle) */
    uint8_t kempston_bits;  /* Active-high 6-bit Kempston {B, A, Up, Down, Left, Right} */
    bool firmware_owns_input;
    bool inject_vkb_rows;   /* Assert headless IO_KB_ON=2 when router disabled (M1/autokey) */
} sd_guest_input_out;

typedef struct {
    uint32_t ui_newly_pressed;
    bool open_actions;
    bool open_radial;
    bool open_vkb;
    bool autokey_finished;
} sd_router_events;

typedef struct {
    sd_input_owner owner;
    bool neutral_required;
    uint8_t escape_mode;
    uint8_t vkb_shortcut;
    uint8_t wheel_shortcut;
    uint32_t escape_hold_start_ms;
    bool escape_holding;
    uint32_t start_hold_start_ms;
    bool start_holding;
    uint32_t sel_hold_start_ms;
    bool sel_holding;
    uint32_t wheel_hold_start_ms;
    bool wheel_holding;
    uint32_t prev_pad;
    sd_btn_binding bindings[SD_SAVE_MAX_BUTTONS];
    sd_btn_binding layer_binds[4]; /* A, B, X, Y menu-layer overrides */
    uint16_t toggle_mask; /* Bits 0..9: button toggles; Bits 10..13: quick action toggles */
    sd_btn_binding action_binds[SD_SAVE_MAX_ACTIONS];
    uint32_t pulse_until_ms[SD_PULSE_SLOTS];
    bool pulse_active[SD_PULSE_SLOTS];
    uint8_t vkb_key_rows[8];
    sd_ctl_macro_step macro_steps[4];
    uint8_t macro_len;
    bool macro_active;
    uint8_t macro_idx;
    uint8_t macro_phase;
    uint32_t macro_next_ms;
    bool autokey_active;
    bool autokey_48k;
    uint8_t autokey_step;
    uint32_t autokey_next_ms;
} sd_input_router;

void sd_router_init(sd_input_router *r, uint8_t escape_mode);
void sd_router_set_owner(sd_input_router *r, sd_input_owner owner);
void sd_router_set_shortcuts(sd_input_router *r, uint8_t escape_mode, uint8_t vkb_shortcut, uint8_t wheel_shortcut);
void sd_router_set_escape_mode(sd_input_router *r, uint8_t escape_mode);
void sd_router_apply_bindings(sd_input_router *r, const sd_btn_binding bindings[SD_SAVE_MAX_BUTTONS]);
void sd_router_set_layer_binds(sd_input_router *r, const sd_btn_binding binds[4]);
void sd_router_set_macro(sd_input_router *r, const sd_ctl_macro_step steps[4], uint8_t len);
void sd_router_start_macro(sd_input_router *r, uint32_t now_ms);
void sd_router_clear_toggles_and_pulses(sd_input_router *r);
void sd_router_start_autokey(sd_input_router *r, bool is_48k, uint32_t now_ms);
void sd_router_stop_autokey(sd_input_router *r);
bool sd_router_autokey_active(const sd_input_router *r);
void sd_router_trigger_action(sd_input_router *r, uint8_t action_idx, const sd_btn_binding *bind,
                              uint32_t now_ms);
void sd_router_set_vkb_rows(sd_input_router *r, const uint8_t rows[8]);
sd_router_events sd_router_step(sd_input_router *r, uint32_t pad_now, uint32_t now_ms,
                                sd_guest_input_out *out);
const char *sd_zx_key_name(uint8_t code);
const char *sd_preset_name(uint8_t preset_id);
const char *sd_pocket_btn_name(uint8_t btn_idx);

#endif
