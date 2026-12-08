/* SPDX-License-Identifier: MIT
 * Single-owner controller arbitration, preset binding, Quick Action / VKB merge,
 * and headless tape autokey state machine for SpectrumDeck M4.
 */
#include "sd_input_router.h"

#include <stddef.h>

/* Matches tools/sd_shell.h bit order for the 10 mappable physical Pocket inputs. */
static const uint32_t k_btn_masks[SD_SAVE_MAX_BUTTONS] = {
    1u << 0, /* Up */
    1u << 1, /* Down */
    1u << 2, /* Left */
    1u << 3, /* Right */
    1u << 4, /* A */
    1u << 5, /* B */
    1u << 6, /* X */
    1u << 7, /* Y */
    1u << 8, /* L */
    1u << 9  /* R */
};

static const uint32_t k_btn_select = 1u << 14;
static const uint32_t k_btn_start = 1u << 15;
static const uint32_t k_btn_l = 1u << 8;
static const uint32_t k_btn_r = 1u << 9;

static void clear_rows(uint8_t rows[8]) {
    for (uint32_t i = 0u; i < 8u; i++) {
        rows[i] = 0xFFu;
    }
}

static void press_zx_code(uint8_t rows[8], uint8_t code, uint8_t flags) {
    if (code < SD_ZX_KEY_COUNT) {
        uint8_t r = (uint8_t)(code / 5u);
        uint8_t b = (uint8_t)(code % 5u);
        rows[r] &= (uint8_t)~(1u << b);
    }
    if (flags & SD_BIND_FLAG_CAPS) {
        rows[0] &= (uint8_t)~(1u << 0);
    }
    if (flags & SD_BIND_FLAG_SYM) {
        rows[7] &= (uint8_t)~(1u << 1);
    }
}

static void apply_binding(const sd_btn_binding *b, uint8_t rows[8], uint8_t *kemp) {
    if (!b) return;
    if (b->kind == SD_BIND_ZX_KEY) {
        press_zx_code(rows, b->code, b->flags);
    } else if (b->kind == SD_BIND_KEMPSTON && b->code < 6u) {
        *kemp |= (uint8_t)(1u << b->code);
    }
}

void sd_router_init(sd_input_router *r, uint8_t escape_mode) {
    if (!r) return;
    uint8_t *raw = (uint8_t *)r;
    for (uint32_t i = 0u; i < (uint32_t)sizeof(*r); i++) {
        raw[i] = 0u;
    }
    clear_rows(r->vkb_key_rows);
    r->owner = SD_OWNER_UI;
    r->neutral_required = true;
    r->escape_mode = (escape_mode <= SD_ESC_L_START_300) ? escape_mode : SD_ESC_START_HOLD_500;
    sd_quick_action init_acts[SD_SAVE_MAX_ACTIONS];
    sd_save_fill_preset(SD_PRESET_KEMPSTON, r->bindings, init_acts);
    for (uint32_t i = 0u; i < SD_SAVE_MAX_ACTIONS; i++) {
        r->action_binds[i] = init_acts[i].bind;
    }
    /* Default Menu Layer keys: A=1, B=2, X=0, Y=ENTER */
    r->layer_binds[0] = (sd_btn_binding){SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 15u, 0u};
    r->layer_binds[1] = (sd_btn_binding){SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 16u, 0u};
    r->layer_binds[2] = (sd_btn_binding){SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 20u, 0u};
    r->layer_binds[3] = (sd_btn_binding){SD_BIND_ZX_KEY, SD_BEHAV_HOLD, 30u, 0u};
}

void sd_router_set_owner(sd_input_router *r, sd_input_owner owner) {
    if (!r) return;
    r->owner = owner;
    r->neutral_required = true;
    r->escape_holding = false;
    r->start_holding = false;
    r->sel_holding = false;
    r->wheel_holding = false;
    r->prev_pad = 0u;
    /* Clear transient button pulses on exit/entry; preserve explicit toggles. */
    for (uint32_t i = 0u; i < SD_SAVE_MAX_BUTTONS; i++) {
        r->pulse_active[i] = false;
    }
}

void sd_router_set_shortcuts(sd_input_router *r, uint8_t escape_mode, uint8_t vkb_shortcut, uint8_t wheel_shortcut) {
    if (!r) return;
    r->escape_mode = (escape_mode <= SD_ESC_L_START_300) ? escape_mode : SD_ESC_START_HOLD_500;
    r->vkb_shortcut = (vkb_shortcut <= SD_VKB_OFF) ? vkb_shortcut : SD_VKB_SELECT_HOLD;
    r->wheel_shortcut = (wheel_shortcut <= SD_WHEEL_BUTTON_ONLY) ? wheel_shortcut : SD_WHEEL_L_R;
    r->escape_holding = false;
    r->start_holding = false;
    r->sel_holding = false;
    r->wheel_holding = false;
}

void sd_router_set_escape_mode(sd_input_router *r, uint8_t escape_mode) {
    if (!r) return;
    sd_router_set_shortcuts(r, escape_mode, r->vkb_shortcut, r->wheel_shortcut);
}

void sd_router_apply_bindings(sd_input_router *r, const sd_btn_binding bindings[SD_SAVE_MAX_BUTTONS]) {
    if (!r || !bindings) return;
    for (uint32_t i = 0u; i < SD_SAVE_MAX_BUTTONS; i++) {
        r->bindings[i] = bindings[i];
        r->pulse_active[i] = false;
    }
    r->toggle_mask &= (uint16_t)~0x03FFu;
}

void sd_router_set_layer_binds(sd_input_router *r, const sd_btn_binding binds[4]) {
    if (!r || !binds) return;
    for (uint32_t i = 0u; i < 4u; i++) {
        r->layer_binds[i] = binds[i];
    }
}

void sd_router_set_macro(sd_input_router *r, const sd_ctl_macro_step steps[4], uint8_t len) {
    if (!r) return;
    r->macro_len = (steps && len <= 4u) ? len : 0u;
    r->macro_active = false;
    r->macro_idx = 0u;
    r->macro_phase = 0u;
    for (uint32_t i = 0u; i < 4u; i++) {
        r->macro_steps[i] = (steps && i < r->macro_len) ? steps[i] : (sd_ctl_macro_step){0u, 0u, 0u, 0u};
    }
}

void sd_router_start_macro(sd_input_router *r, uint32_t now_ms) {
    if (!r || r->macro_len == 0u) return;
    r->macro_active = true;
    r->macro_idx = 0u;
    r->macro_phase = 0u;
    uint32_t hold_ms = (uint32_t)(r->macro_steps[0].hold_10ms ? r->macro_steps[0].hold_10ms : 10u) * 10u;
    r->macro_next_ms = now_ms + hold_ms;
}

void sd_router_clear_toggles_and_pulses(sd_input_router *r) {
    if (!r) return;
    r->toggle_mask = 0u;
    r->macro_active = false;
    r->macro_idx = 0u;
    for (uint32_t i = 0u; i < SD_PULSE_SLOTS; i++) {
        r->pulse_active[i] = false;
    }
    clear_rows(r->vkb_key_rows);
}

void sd_router_start_autokey(sd_input_router *r, bool is_48k, uint32_t now_ms) {
    if (!r) return;
    r->autokey_active = true;
    r->autokey_48k = is_48k;
    r->autokey_step = 0u;
    r->autokey_next_ms = now_ms + 2500u;
}

void sd_router_stop_autokey(sd_input_router *r) {
    if (!r) return;
    r->autokey_active = false;
    r->autokey_step = 0u;
}

bool sd_router_autokey_active(const sd_input_router *r) {
    return r ? r->autokey_active : false;
}

void sd_router_trigger_action(sd_input_router *r, uint8_t action_idx, const sd_btn_binding *bind,
                              uint32_t now_ms) {
    if (!r || action_idx >= SD_SAVE_MAX_ACTIONS || !bind) return;
    r->action_binds[action_idx] = *bind;
    uint32_t slot = SD_SAVE_MAX_BUTTONS + (uint32_t)action_idx;
    if (bind->behavior == SD_BEHAV_TOGGLE) {
        r->toggle_mask ^= (uint16_t)(1u << slot);
        r->pulse_active[slot] = false;
    } else {
        r->pulse_active[slot] = true;
        r->pulse_until_ms[slot] = now_ms + SD_PULSE_DEFAULT_MS;
    }
}

void sd_router_set_vkb_rows(sd_input_router *r, const uint8_t rows[8]) {
    if (!r) return;
    if (!rows) {
        clear_rows(r->vkb_key_rows);
        return;
    }
    for (uint32_t i = 0u; i < 8u; i++) {
        r->vkb_key_rows[i] = (uint8_t)(rows[i] | 0xE0u);
    }
}

static bool step_autokey(sd_input_router *r, uint32_t now_ms, uint8_t rows[8]) {
    static const uint8_t k_seq48[7][2] = {
        {33u, 0u},                /* J (LOAD) */
        {255u, 0u},               /* release */
        {25u, SD_BIND_FLAG_SYM},  /* " (Sym+P) */
        {255u, 0u},               /* release */
        {25u, SD_BIND_FLAG_SYM},  /* " */
        {255u, 0u},               /* release */
        {30u, 0u}                 /* ENTER */
    };
    if (!r->autokey_active) return false;
    if ((int32_t)(now_ms - r->autokey_next_ms) < 0) {
        /* Hold current step's key state between step transitions after first key begins. */
        if (r->autokey_step > 0u) {
            if (!r->autokey_48k) {
                if (r->autokey_step == 1u) press_zx_code(rows, 30u, 0u);
            } else if (r->autokey_step <= 7u) {
                uint8_t idx = (uint8_t)(r->autokey_step - 1u);
                if (k_seq48[idx][0] < SD_ZX_KEY_COUNT) {
                    press_zx_code(rows, k_seq48[idx][0], k_seq48[idx][1]);
                }
            }
        }
        return false;
    }

    if (!r->autokey_48k) {
        if (r->autokey_step == 0u) {
            press_zx_code(rows, 30u, 0u); /* ENTER on 128K Tape Loader */
            r->autokey_step = 1u;
            r->autokey_next_ms = now_ms + 150u;
            return false;
        }
        r->autokey_active = false;
        r->autokey_step = 0u;
        return true;
    }

    if (r->autokey_step < 7u) {
        uint8_t idx = r->autokey_step;
        if (k_seq48[idx][0] < SD_ZX_KEY_COUNT) {
            press_zx_code(rows, k_seq48[idx][0], k_seq48[idx][1]);
        }
        r->autokey_step++;
        r->autokey_next_ms = now_ms + 120u;
        return false;
    }
    r->autokey_active = false;
    r->autokey_step = 0u;
    return true;
}

static void step_macro(sd_input_router *r, uint32_t now_ms, uint8_t rows[8]) {
    if (!r->macro_active || r->macro_idx >= r->macro_len) {
        r->macro_active = false;
        return;
    }
    while (r->macro_active && (int32_t)(now_ms - r->macro_next_ms) >= 0) {
        const sd_ctl_macro_step *st = &r->macro_steps[r->macro_idx];
        if (r->macro_phase == 0u && st->gap_10ms > 0u) {
            r->macro_phase = 1u;
            r->macro_next_ms += (uint32_t)st->gap_10ms * 10u;
        } else {
            r->macro_idx++;
            if (r->macro_idx >= r->macro_len) {
                r->macro_active = false;
                return;
            }
            r->macro_phase = 0u;
            const sd_ctl_macro_step *nx = &r->macro_steps[r->macro_idx];
            uint32_t hold_ms = (uint32_t)(nx->hold_10ms ? nx->hold_10ms : 10u) * 10u;
            r->macro_next_ms += hold_ms;
        }
    }
    if (r->macro_active && r->macro_phase == 0u && r->macro_idx < r->macro_len) {
        const sd_ctl_macro_step *cur = &r->macro_steps[r->macro_idx];
        if (cur->code < SD_ZX_KEY_COUNT) {
            press_zx_code(rows, cur->code, cur->flags);
        }
    }
}

sd_router_events sd_router_step(sd_input_router *r, uint32_t pad_now, uint32_t now_ms,
                                sd_guest_input_out *out) {
    sd_router_events ev;
    ev.ui_newly_pressed = 0u;
    ev.open_actions = false;
    ev.open_radial = false;
    ev.open_vkb = false;
    ev.autokey_finished = false;
    if (!r || !out) return ev;

    clear_rows(out->key_rows);
    out->kempston_bits = 0u;
    out->firmware_owns_input = true;
    out->inject_vkb_rows = r->autokey_active;

    /* Always step active pulses, toggles, VKB, macro, and autokey even while waiting for neutral. */
    for (uint32_t i = 0u; i < SD_PULSE_SLOTS; i++) {
        if (r->pulse_active[i]) {
            if ((int32_t)(now_ms - r->pulse_until_ms[i]) >= 0) {
                r->pulse_active[i] = false;
            } else {
                const sd_btn_binding *b = (i < SD_SAVE_MAX_BUTTONS)
                    ? &r->bindings[i]
                    : &r->action_binds[i - SD_SAVE_MAX_BUTTONS];
                apply_binding(b, out->key_rows, &out->kempston_bits);
            }
        }
        if (r->toggle_mask & (uint16_t)(1u << i)) {
            const sd_btn_binding *b = (i < SD_SAVE_MAX_BUTTONS)
                ? &r->bindings[i]
                : &r->action_binds[i - SD_SAVE_MAX_BUTTONS];
            apply_binding(b, out->key_rows, &out->kempston_bits);
        }
    }
    for (uint32_t row = 0u; row < 8u; row++) {
        out->key_rows[row] &= (uint8_t)(r->vkb_key_rows[row] | 0xE0u);
    }
    step_macro(r, now_ms, out->key_rows);
    if (step_autokey(r, now_ms, out->key_rows)) {
        ev.autokey_finished = true;
    }

    if (r->neutral_required) {
        if (pad_now == 0u) {
            r->neutral_required = false;
            r->prev_pad = 0u;
        }
        return ev;
    }

    uint32_t newly = pad_now & ~r->prev_pad;
    r->prev_pad = pad_now;

    if (r->owner != SD_OWNER_GUEST) {
        ev.ui_newly_pressed = newly;
        return ev;
    }

    /* Check live Menu escape chord/hold arbitration while guest owns screen. */
    uint32_t esc_mask = (r->escape_mode == SD_ESC_L_START_300)
                            ? (k_btn_l | k_btn_start)
                            : (k_btn_start | k_btn_select);
    if ((pad_now & esc_mask) == esc_mask) {
        if (!r->escape_holding) {
            r->escape_holding = true;
            r->escape_hold_start_ms = now_ms;
        } else if ((uint32_t)(now_ms - r->escape_hold_start_ms) >= 300u) {
            ev.open_actions = true;
            sd_router_set_owner(r, SD_OWNER_ACTIONS);
            clear_rows(out->key_rows);
            out->kempston_bits = 0u;
            return ev;
        }
    } else {
        r->escape_holding = false;
    }

    /* Long Start (500 ms) -> Menu (only when escape_mode == SD_ESC_START_HOLD_500) */
    if (r->escape_mode == SD_ESC_START_HOLD_500 &&
        (pad_now & (k_btn_start | k_btn_select)) == k_btn_start) {
        if (!r->start_holding) {
            r->start_holding = true;
            r->start_hold_start_ms = now_ms;
        } else if ((uint32_t)(now_ms - r->start_hold_start_ms) >= 500u) {
            ev.open_actions = true;
            sd_router_set_owner(r, SD_OWNER_ACTIONS);
            clear_rows(out->key_rows);
            out->kempston_bits = 0u;
            return ev;
        }
    } else {
        r->start_holding = false;
    }

    /* Virtual Keyboard global shortcut */
    bool vkb_cond = false;
    uint32_t vkb_ms = 500u;
    if (r->vkb_shortcut == SD_VKB_SELECT_HOLD) {
        vkb_cond = (pad_now & (k_btn_start | k_btn_select | k_btn_l | k_btn_r)) == k_btn_select;
        vkb_ms = 500u;
    } else if (r->vkb_shortcut == SD_VKB_L_SELECT) {
        vkb_cond = (pad_now & (k_btn_l | k_btn_select | k_btn_start)) == (k_btn_l | k_btn_select);
        vkb_ms = 300u;
    }
    if (vkb_cond) {
        if (!r->sel_holding) {
            r->sel_holding = true;
            r->sel_hold_start_ms = now_ms;
        } else if ((uint32_t)(now_ms - r->sel_hold_start_ms) >= vkb_ms) {
            ev.open_vkb = true;
            sd_router_set_owner(r, SD_OWNER_ACTIONS);
            clear_rows(out->key_rows);
            out->kempston_bits = 0u;
            return ev;
        }
    } else {
        r->sel_holding = false;
    }

    /* Quick Wheel global shortcut */
    bool wheel_cond = false;
    if (r->wheel_shortcut == SD_WHEEL_L_R) {
        wheel_cond = (pad_now & (k_btn_l | k_btn_r | k_btn_start | k_btn_select)) == (k_btn_l | k_btn_r);
    } else if (r->wheel_shortcut == SD_WHEEL_R_SELECT) {
        wheel_cond = (pad_now & (k_btn_r | k_btn_select | k_btn_start)) == (k_btn_r | k_btn_select);
    }
    if (wheel_cond) {
        if (!r->wheel_holding) {
            r->wheel_holding = true;
            r->wheel_hold_start_ms = now_ms;
        } else if ((uint32_t)(now_ms - r->wheel_hold_start_ms) >= 250u) {
            ev.open_radial = true;
            sd_router_set_owner(r, SD_OWNER_ACTIONS);
            clear_rows(out->key_rows);
            out->kempston_bits = 0u;
            return ev;
        }
    } else {
        r->wheel_holding = false;
    }

    bool suppress_l_chord =
        (r->escape_mode == SD_ESC_L_START_300 && (pad_now & k_btn_start) != 0u) ||
        (r->vkb_shortcut == SD_VKB_L_SELECT && (pad_now & k_btn_select) != 0u) ||
        (r->wheel_shortcut == SD_WHEEL_L_R && (pad_now & k_btn_r) != 0u);
    bool suppress_r_chord =
        (r->wheel_shortcut == SD_WHEEL_R_SELECT && (pad_now & k_btn_select) != 0u) ||
        (r->wheel_shortcut == SD_WHEEL_L_R && (pad_now & k_btn_l) != 0u);
    bool layer_held = false;
    for (uint32_t i = 0u; i < SD_SAVE_MAX_BUTTONS; i++) {
        if (suppress_l_chord && k_btn_masks[i] == k_btn_l) continue;
        if (suppress_r_chord && k_btn_masks[i] == k_btn_r) continue;
        bool down = (pad_now & k_btn_masks[i]) != 0u;
        bool edge = (newly & k_btn_masks[i]) != 0u;
        if (edge && r->bindings[i].kind == SD_BIND_RADIAL) {
            ev.open_radial = true;
            sd_router_set_owner(r, SD_OWNER_ACTIONS);
            clear_rows(out->key_rows);
            out->kempston_bits = 0u;
            return ev;
        }
        if (edge && r->bindings[i].kind == SD_BIND_VKB) {
            ev.open_vkb = true;
            sd_router_set_owner(r, SD_OWNER_ACTIONS);
            clear_rows(out->key_rows);
            out->kempston_bits = 0u;
            return ev;
        }
        if (edge && r->bindings[i].kind == SD_BIND_MACRO) {
            sd_router_start_macro(r, now_ms);
        }
        if (down && r->bindings[i].kind == SD_BIND_LAYER) {
            layer_held = true;
        }
    }

    for (uint32_t i = 0u; i < SD_SAVE_MAX_BUTTONS; i++) {
        if (suppress_l_chord && k_btn_masks[i] == k_btn_l) {
            continue;
        }
        if (suppress_r_chord && k_btn_masks[i] == k_btn_r) {
            continue;
        }
        bool down = (pad_now & k_btn_masks[i]) != 0u;
        bool edge = (newly & k_btn_masks[i]) != 0u;
        const sd_btn_binding *b = (layer_held && i >= 4u && i < 8u && r->layer_binds[i - 4u].kind != SD_BIND_NONE)
            ? &r->layer_binds[i - 4u]
            : &r->bindings[i];
        if (b->behavior == SD_BEHAV_HOLD || (layer_held && i >= 4u && i < 8u)) {
            if (down) apply_binding(b, out->key_rows, &out->kempston_bits);
        } else if (b->behavior == SD_BEHAV_PULSE) {
            if (edge) {
                r->pulse_active[i] = true;
                r->pulse_until_ms[i] = now_ms + SD_PULSE_DEFAULT_MS;
                apply_binding(b, out->key_rows, &out->kempston_bits);
            }
        } else if (b->behavior == SD_BEHAV_TOGGLE) {
            if (edge) {
                r->toggle_mask ^= (uint16_t)(1u << i);
                if (r->toggle_mask & (uint16_t)(1u << i)) {
                    apply_binding(b, out->key_rows, &out->kempston_bits);
                }
            }
        }
    }
    return ev;
}

const char *sd_zx_key_name(uint8_t code) {
    static const char *const k_names[SD_ZX_KEY_COUNT] = {
        "CAPS", "Z", "X", "C", "V",
        "A", "S", "D", "F", "G",
        "Q", "W", "E", "R", "T",
        "1", "2", "3", "4", "5",
        "0", "9", "8", "7", "6",
        "P", "O", "I", "U", "Y",
        "ENTER", "L", "K", "J", "H",
        "SPACE", "SYM", "M", "N", "B"
    };
    return (code < SD_ZX_KEY_COUNT) ? k_names[code] : "---";
}

const char *sd_preset_name(uint8_t preset_id) {
    static const char *const k_presets[6] = {
        "Kempston", "Sinclair I", "Sinclair II", "Cursor", "QAOP+Space", "Custom"
    };
    return (preset_id < 6u) ? k_presets[preset_id] : "Custom";
}

const char *sd_pocket_btn_name(uint8_t btn_idx) {
    static const char *const k_btns[SD_SAVE_MAX_BUTTONS] = {
        "Up", "Down", "Left", "Right", "A", "B", "X", "Y", "L", "R"
    };
    return (btn_idx < SD_SAVE_MAX_BUTTONS) ? k_btns[btn_idx] : "?";
}
