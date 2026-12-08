/* SPDX-License-Identifier: MIT
 * Structure-aware fuzzer & fault-injection oracle for M4 sd_save_store and sd_input_router.
 */
#include "sd_input_router.h"
#include "sd_save_store.h"

#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    uint8_t mem[SD_SAVE_TOTAL_BYTES];
    bool ready;
    int fail_after_writes;
    int writes_seen;
} mock_bram;

static bool bram_read(void *ctx, uint32_t off, uint8_t *dst, uint32_t len) {
    mock_bram *b = (mock_bram *)ctx;
    if (off + len > SD_SAVE_TOTAL_BYTES) return false;
    memcpy(dst, b->mem + off, len);
    return true;
}

static bool bram_write(void *ctx, uint32_t off, const uint8_t *src, uint32_t len) {
    mock_bram *b = (mock_bram *)ctx;
    if (off + len > SD_SAVE_TOTAL_BYTES) return false;
    b->writes_seen++;
    if (b->fail_after_writes > 0 && b->writes_seen >= b->fail_after_writes) {
        uint32_t partial = (len > 4u) ? (len / 2u) : 0u;
        if (partial > 0u) memcpy(b->mem + off, src, partial);
        return false;
    }
    memcpy(b->mem + off, src, len);
    return true;
}

static bool bram_is_ready(void *ctx) {
    mock_bram *b = (mock_bram *)ctx;
    return b->ready;
}

static const sd_save_ops k_ops = {bram_read, bram_write, bram_is_ready};

static uint32_t xorshift32(uint32_t *s) {
    uint32_t x = *s;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *s = x;
    return x;
}

static void test_save_store_lifecycle_and_faults(void) {
    const uint8_t check_vec[] = "123456789";
    assert(sd_save_crc32(check_vec, 9u) == 0xCBF43926u);

    mock_bram bram;
    memset(&bram, 0xFF, sizeof(bram));
    bram.ready = true;
    bram.fail_after_writes = 0;

    sd_save_store st;
    assert(sd_save_load(&st, &k_ops, &bram) == SD_SAVE_DEFAULTED);
    assert(st.data.global.escape_mode == SD_ESC_START_SELECT_300);
    assert(st.data.profile_count == 0u);

    /* Create custom release override -> commit to Gen 1 (slot 0) */
    uint8_t gid[16];
    memset(gid, 0x42, sizeof(gid));
    sd_release_profile *p = sd_save_find_or_create_profile(&st.data, gid);
    assert(p != NULL && st.data.profile_count == 1u);
    p->preset_id = SD_PRESET_QAOP_SPACE;
    sd_save_fill_preset(SD_PRESET_QAOP_SPACE, p->bindings, p->actions);
    st.data.global.escape_mode = SD_ESC_SELECT_600;
    assert(sd_save_commit(&st) == SD_SAVE_OK);
    assert(st.active_slot == 0u && st.active_gen == 1u);

    /* Reload cleanly from BRAM (slot 1 still 0xFF -> should report SD_SAVE_OK) */
    sd_save_store st2;
    assert(sd_save_load(&st2, &k_ops, &bram) == SD_SAVE_OK);
    assert(st2.active_gen == 1u && st2.data.global.escape_mode == SD_ESC_SELECT_600);
    assert(st2.data.profile_count == 1u && st2.data.profiles[0].preset_id == SD_PRESET_QAOP_SPACE);

    /* Commit Gen 2 to slot 1 */
    st2.data.global.cpu_speed = 3u;
    assert(sd_save_commit(&st2) == SD_SAVE_OK);
    assert(st2.active_slot == 1u && st2.active_gen == 2u);

    /* Session-only fallback when APF allcomplete not ready, then clean retry */
    bram.ready = false;
    st2.data.global.border_mode = 1u;
    assert(sd_save_commit(&st2) == SD_SAVE_SESSION_ONLY);
    assert(st2.data.global.border_mode == 1u);
    bram.ready = true;
    assert(sd_save_commit(&st2) == SD_SAVE_OK);
    assert(st2.active_slot == 0u && st2.active_gen == 3u);

    /* Fault injection mid-write (power cut during write step 1, 2, 3) must preserve Gen 3 in slot 0 */
    for (int step = 1; step <= 3; step++) {
        mock_bram fault_bram = bram;
        fault_bram.fail_after_writes = step;
        fault_bram.writes_seen = 0;
        sd_save_store fst = st2;
        fst.ctx = &fault_bram;
        fst.data.global.cpu_speed = 4u;
        assert(sd_save_commit(&fst) == SD_SAVE_SESSION_ONLY);

        sd_save_store rec;
        fault_bram.fail_after_writes = 0;
        sd_save_status rstat = sd_save_load(&rec, &k_ops, &fault_bram);
        assert(rstat == SD_SAVE_OK || rstat == SD_SAVE_RECOVERED_PREV);
        assert(rec.active_gen == 3u);
        assert(rec.data.global.cpu_speed == 3u);
    }

    /* Payload bit-flip in newest Gen 3 (slot 0) must fall back to Gen 2 (slot 1) */
    mock_bram flip_bram = bram;
    flip_bram.mem[SD_SAVE_HDR_BYTES + 2u] ^= 0x80u;
    sd_save_store rec2;
    assert(sd_save_load(&rec2, &k_ops, &flip_bram) == SD_SAVE_RECOVERED_PREV);
    assert(rec2.active_gen == 2u && rec2.active_slot == 1u && rec2.data.global.border_mode == 0u);

    /* Header bit-flip in Gen 3 must fall back to Gen 2 */
    mock_bram hflip_bram = bram;
    hflip_bram.mem[12] ^= 0x01u;
    assert(sd_save_load(&rec2, &k_ops, &hflip_bram) == SD_SAVE_RECOVERED_PREV);
    assert(rec2.active_gen == 2u);

    /* LRU profile eviction across 28 releases stays bounded at 24 */
    sd_save_store evict_st;
    sd_save_defaults(&evict_st.data);
    for (uint8_t k = 0u; k < 28u; k++) {
        uint8_t g[16];
        memset(g, k, sizeof(g));
        sd_release_profile *rp = sd_save_find_or_create_profile(&evict_st.data, g);
        assert(rp != NULL);
    }
    assert(evict_st.data.profile_count == SD_SAVE_MAX_PROFILES);
    assert(evict_st.data.profiles[0].game_id[0] == 4u);
    assert(evict_st.data.profiles[SD_SAVE_MAX_PROFILES - 1u].game_id[0] == 27u);
}

static void fuzz_corrupted_save_buffers(void) {
    mock_bram bram;
    bram.ready = true;
    bram.fail_after_writes = 0;
    uint32_t rng = 0xA5A55A5Au;
    sd_save_store st;

    for (int iter = 0; iter < 4000; iter++) {
        for (uint32_t w = 0u; w < SD_SAVE_TOTAL_BYTES / 4u; w++) {
            uint32_t v = xorshift32(&rng);
            memcpy(bram.mem + w * 4u, &v, 4u);
        }
        /* Inject near-valid headers on half of cases so parser/CRC paths get hammered. */
        if ((iter & 1) == 0) {
            memcpy(bram.mem, "SDEKSAV1", 8u);
            bram.mem[8] = 1u;
            bram.mem[9] = 0u;
        }
        sd_save_status rc = sd_save_load(&st, &k_ops, &bram);
        assert(rc == SD_SAVE_DEFAULTED || rc == SD_SAVE_RECOVERED_PREV || rc == SD_SAVE_OK);
        assert(st.data.profile_count <= SD_SAVE_MAX_PROFILES);
        assert(st.data.global.escape_mode <= SD_ESC_L_START_300);
        assert(st.data.global.default_preset < SD_PRESET_CUSTOM);
    }
}

static void test_input_router(void) {
    sd_input_router r;
    sd_guest_input_out out;
    sd_router_events ev;
    sd_router_init(&r, SD_ESC_START_SELECT_300);

    /* Neutral-input gate: held button on SD_OWNER_UI switch must NOT emit rising edges */
    ev = sd_router_step(&r, 1u << 4, 100u, &out);
    assert(ev.ui_newly_pressed == 0u && out.kempston_bits == 0u);
    ev = sd_router_step(&r, 0u, 116u, &out);
    assert(ev.ui_newly_pressed == 0u);
    ev = sd_router_step(&r, 1u << 4, 132u, &out);
    assert(ev.ui_newly_pressed == (1u << 4));

    /* Switch to GUEST with A held -> MUST require neutral before firing Kempston Fire1 */
    sd_router_set_owner(&r, SD_OWNER_GUEST);
    ev = sd_router_step(&r, 1u << 4, 148u, &out);
    assert(out.kempston_bits == 0u);
    ev = sd_router_step(&r, 0u, 164u, &out);
    assert(out.kempston_bits == 0u);
    ev = sd_router_step(&r, 1u << 4, 180u, &out);
    assert(out.kempston_bits == (1u << 4));

    /* QAOP+Space preset exact matrix checks */
    sd_btn_binding qbinds[SD_SAVE_MAX_BUTTONS];
    sd_quick_action qacts[SD_SAVE_MAX_ACTIONS];
    sd_save_fill_preset(SD_PRESET_QAOP_SPACE, qbinds, qacts);
    sd_router_apply_bindings(&r, qbinds);
    /* Press Up (Q -> row 2 bit 0) + A (SPACE -> row 7 bit 0) */
    ev = sd_router_step(&r, (1u << 0) | (1u << 4), 200u, &out);
    assert((out.key_rows[2] & 1u) == 0u);
    assert((out.key_rows[7] & 1u) == 0u);
    assert(out.kempston_bits == 0u);

    /* Pulse and Toggle behavior check on button X (index 6) and Y (index 7) */
    qbinds[6].kind = SD_BIND_ZX_KEY; qbinds[6].behavior = SD_BEHAV_PULSE; qbinds[6].code = 15u; /* '1' row 3 bit 0 */
    qbinds[7].kind = SD_BIND_ZX_KEY; qbinds[7].behavior = SD_BEHAV_TOGGLE; qbinds[7].code = 16u; /* '2' row 3 bit 1 */
    sd_router_apply_bindings(&r, qbinds);
    ev = sd_router_step(&r, (1u << 6) | (1u << 7), 300u, &out);
    assert((out.key_rows[3] & 0x03u) == 0x00u);
    /* After release: pulse still holds until 400ms, toggle stays active */
    ev = sd_router_step(&r, 0u, 350u, &out);
    assert((out.key_rows[3] & 0x03u) == 0x00u);
    ev = sd_router_step(&r, 0u, 405u, &out);
    assert((out.key_rows[3] & 0x03u) == 0x01u); /* pulse expired, toggle remains active */

    /* Escape Start+Select 300ms arbitration: <300ms does not fire; >=300ms opens Action Tray & sets neutral */
    ev = sd_router_step(&r, (1u << 14) | (1u << 15), 500u, &out);
    assert(!ev.open_actions && r.owner == SD_OWNER_GUEST);
    ev = sd_router_step(&r, (1u << 14) | (1u << 15), 780u, &out);
    assert(!ev.open_actions);
    ev = sd_router_step(&r, (1u << 14) | (1u << 15), 805u, &out);
    assert(ev.open_actions && r.owner == SD_OWNER_ACTIONS && out.kempston_bits == 0u);
    /* Still holding buttons in ACTIONS must NOT emit UI presses until neutral */
    ev = sd_router_step(&r, (1u << 4), 820u, &out);
    assert(ev.ui_newly_pressed == 0u);
    /* Explicit toggle persists across owner change! */
    assert((out.key_rows[3] & 0x02u) == 0u);
    sd_router_step(&r, 0u, 835u, &out);

    /* Action Tray quick action trigger + release */
    sd_btn_binding act_bind = {SD_BIND_ZX_KEY, SD_BEHAV_PULSE, 30u, 0u}; /* ENTER row 6 bit 0 */
    sd_router_trigger_action(&r, 3u, &act_bind, 900u);
    ev = sd_router_step(&r, 0u, 910u, &out);
    assert((out.key_rows[6] & 0x01u) == 0u);
    ev = sd_router_step(&r, 0u, 1005u, &out);
    assert((out.key_rows[6] & 0x01u) == 0x01u);

    /* Headless 48K autokey J "" ENTER sequence */
    sd_router_clear_toggles_and_pulses(&r);
    sd_router_start_autokey(&r, true, 2000u);
    bool saw_j = false, saw_quote = false, saw_enter = false, finished = false;
    for (uint32_t t = 2000u; t <= 6000u; t += 20u) {
        ev = sd_router_step(&r, 0u, t, &out);
        if ((out.key_rows[6] & (1u << 3)) == 0u) saw_j = true;
        if ((out.key_rows[7] & (1u << 1)) == 0u && (out.key_rows[5] & (1u << 0)) == 0u) saw_quote = true;
        if ((out.key_rows[6] & (1u << 0)) == 0u) saw_enter = true;
        if (ev.autokey_finished) {
            finished = true;
            break;
        }
    }
    assert(saw_j && saw_quote && saw_enter && finished);

    /* Universal Controls: default L opens Quick Wheel, Layer Shift & Macro */
    sd_router_clear_toggles_and_pulses(&r);
    sd_save_fill_preset(0u, qbinds, qacts);
    sd_router_apply_bindings(&r, qbinds);
    sd_router_set_owner(&r, SD_OWNER_GUEST);
    ev = sd_router_step(&r, 0u, 7000u, &out);
    assert(!ev.open_radial);
    /* Default L (bit 8) triggers open_radial cleanly without corrupting ZX matrix */
    ev = sd_router_step(&r, (1u << 8), 7016u, &out);
    assert(ev.open_radial);
    assert(sd_router_step(&r, 0u, 7032u, &out).open_radial == false);

    /* Bind R (bit 9) to SD_BIND_LAYER and verify A emits layer_binds[0] (default '1' -> row 3 bit 0) */
    qbinds[9].kind = SD_BIND_LAYER; qbinds[9].behavior = SD_BEHAV_HOLD; qbinds[9].code = 0u; qbinds[9].flags = 0u;
    qbinds[8].kind = SD_BIND_MACRO; qbinds[8].behavior = SD_BEHAV_HOLD; qbinds[8].code = 0u; qbinds[8].flags = 0u;
    sd_router_apply_bindings(&r, qbinds);
    sd_ctl_macro_step msteps[4];
    memset(msteps, 0, sizeof(msteps));
    msteps[0].code = 16u; msteps[0].hold_10ms = 4u; msteps[0].gap_10ms = 2u; /* '2' row 3 bit 1 */
    msteps[1].code = 30u; msteps[1].hold_10ms = 4u; msteps[1].gap_10ms = 0u; /* ENTER row 6 bit 0 */
    sd_router_set_macro(&r, msteps, 2u);
    /* Return router to GUEST and neutral before testing Layer Shift + Macro */
    sd_router_set_owner(&r, SD_OWNER_GUEST);
    (void)sd_router_step(&r, 0u, 7050u, &out);
    /* Hold R + A -> shifted key '1' (row 3 bit 0) instead of SPACE */
    ev = sd_router_step(&r, (1u << 9) | (1u << 4), 7100u, &out);
    assert((out.key_rows[3] & 1u) == 0u);
    assert((out.key_rows[7] & 1u) == 1u);
    ev = sd_router_step(&r, 0u, 7120u, &out);

    /* Press L (SD_BIND_MACRO) -> plays '2' then ENTER across timed sequence */
    bool saw_m2 = false, saw_menter = false;
    ev = sd_router_step(&r, (1u << 8), 7200u, &out);
    for (uint32_t t = 7200u; t <= 7350u; t += 10u) {
        ev = sd_router_step(&r, 0u, t, &out);
        if ((out.key_rows[3] & (1u << 1)) == 0u) saw_m2 = true;
        if ((out.key_rows[6] & 1u) == 0u) saw_menter = true;
    }
    assert(saw_m2 && saw_menter);

    /* Long Start (500 ms) -> Action Tray */
    sd_router_set_owner(&r, SD_OWNER_GUEST);
    (void)sd_router_step(&r, 0u, 8000u, &out);
    ev = sd_router_step(&r, (1u << 15), 8010u, &out);
    assert(!ev.open_actions && r.owner == SD_OWNER_GUEST);
    ev = sd_router_step(&r, (1u << 15), 8490u, &out);
    assert(!ev.open_actions && r.owner == SD_OWNER_GUEST);
    ev = sd_router_step(&r, (1u << 15), 8515u, &out);
    assert(ev.open_actions && r.owner == SD_OWNER_ACTIONS);
    (void)sd_router_step(&r, 0u, 8530u, &out);

    /* Long Select (500 ms) -> Virtual Keyboard */
    sd_router_set_owner(&r, SD_OWNER_GUEST);
    (void)sd_router_step(&r, 0u, 9000u, &out);
    ev = sd_router_step(&r, (1u << 14), 9010u, &out);
    assert(!ev.open_vkb && r.owner == SD_OWNER_GUEST);
    ev = sd_router_step(&r, (1u << 14), 9490u, &out);
    assert(!ev.open_vkb && r.owner == SD_OWNER_GUEST);
    ev = sd_router_step(&r, (1u << 14), 9515u, &out);
    assert(ev.open_vkb && r.owner == SD_OWNER_ACTIONS);
    (void)sd_router_step(&r, 0u, 9530u, &out);

    /* L+R (250 ms) -> Quick Wheel with chord passthrough suppression on L (RADIAL) and R (SPACE) */
    sd_save_fill_preset(SD_PRESET_KEMPSTON, qbinds, qacts);
    sd_router_apply_bindings(&r, qbinds);
    sd_router_set_shortcuts(&r, SD_ESC_START_HOLD_500, SD_VKB_SELECT_HOLD, SD_WHEEL_L_R);
    sd_router_set_owner(&r, SD_OWNER_GUEST);
    (void)sd_router_step(&r, 0u, 10000u, &out);
    ev = sd_router_step(&r, (1u << 8) | (1u << 9), 10010u, &out);
    assert(!ev.open_radial && r.owner == SD_OWNER_GUEST && (out.key_rows[7] & 1u) == 1u);
    ev = sd_router_step(&r, (1u << 8) | (1u << 9), 10240u, &out);
    assert(!ev.open_radial && r.owner == SD_OWNER_GUEST && (out.key_rows[7] & 1u) == 1u);
    ev = sd_router_step(&r, (1u << 8) | (1u << 9), 10270u, &out);
    assert(ev.open_radial && r.owner == SD_OWNER_ACTIONS && out.kempston_bits == 0u && (out.key_rows[7] & 1u) == 1u);
    (void)sd_router_step(&r, 0u, 10290u, &out);

    /* R+Select (250 ms) -> Quick Wheel with chord suppression on R (SPACE) */
    sd_router_set_shortcuts(&r, SD_ESC_START_HOLD_500, SD_VKB_SELECT_HOLD, SD_WHEEL_R_SELECT);
    sd_router_set_owner(&r, SD_OWNER_GUEST);
    (void)sd_router_step(&r, 0u, 10500u, &out);
    ev = sd_router_step(&r, (1u << 9) | (1u << 14), 10510u, &out);
    assert(!ev.open_radial && r.owner == SD_OWNER_GUEST && (out.key_rows[7] & 1u) == 1u);
    ev = sd_router_step(&r, (1u << 9) | (1u << 14), 10740u, &out);
    assert(!ev.open_radial && (out.key_rows[7] & 1u) == 1u);
    ev = sd_router_step(&r, (1u << 9) | (1u << 14), 10770u, &out);
    assert(ev.open_radial && r.owner == SD_OWNER_ACTIONS && (out.key_rows[7] & 1u) == 1u);
    (void)sd_router_step(&r, 0u, 10790u, &out);

    /* L+Select (300 ms) -> Virtual Keyboard with chord suppression on L (RADIAL) */
    sd_router_set_shortcuts(&r, SD_ESC_START_HOLD_500, SD_VKB_L_SELECT, SD_WHEEL_BUTTON_ONLY);
    sd_router_set_owner(&r, SD_OWNER_GUEST);
    (void)sd_router_step(&r, 0u, 11000u, &out);
    ev = sd_router_step(&r, (1u << 8) | (1u << 14), 11010u, &out);
    assert(!ev.open_vkb && !ev.open_radial && r.owner == SD_OWNER_GUEST);
    ev = sd_router_step(&r, (1u << 8) | (1u << 14), 11290u, &out);
    assert(!ev.open_vkb && !ev.open_radial && r.owner == SD_OWNER_GUEST);
    ev = sd_router_step(&r, (1u << 8) | (1u << 14), 11320u, &out);
    assert(ev.open_vkb && r.owner == SD_OWNER_ACTIONS);
    (void)sd_router_step(&r, 0u, 11340u, &out);

    /* L+Start (300 ms) -> Action Tray with chord suppression on L (RADIAL) */
    sd_router_set_shortcuts(&r, SD_ESC_L_START_300, SD_VKB_OFF, SD_WHEEL_BUTTON_ONLY);
    sd_router_set_owner(&r, SD_OWNER_GUEST);
    (void)sd_router_step(&r, 0u, 11500u, &out);
    ev = sd_router_step(&r, (1u << 8) | (1u << 15), 11510u, &out);
    assert(!ev.open_actions && !ev.open_radial && r.owner == SD_OWNER_GUEST);
    ev = sd_router_step(&r, (1u << 8) | (1u << 15), 11820u, &out);
    assert(ev.open_actions && r.owner == SD_OWNER_ACTIONS);
    (void)sd_router_step(&r, 0u, 11840u, &out);

    /* Per-button SD_BIND_VKB trigger on X (bit 6) */
    qbinds[6].kind = SD_BIND_VKB; qbinds[6].behavior = SD_BEHAV_HOLD; qbinds[6].code = 0u; qbinds[6].flags = 0u;
    sd_router_apply_bindings(&r, qbinds);
    sd_router_set_owner(&r, SD_OWNER_GUEST);
    (void)sd_router_step(&r, 0u, 12000u, &out);
    ev = sd_router_step(&r, (1u << 6), 12016u, &out);
    assert(ev.open_vkb && r.owner == SD_OWNER_ACTIONS && out.kempston_bits == 0u);
    (void)sd_router_step(&r, 0u, 12032u, &out);
    sd_router_set_owner(&r, SD_OWNER_GUEST);
}

int main(void) {
    test_save_store_lifecycle_and_faults();
    fuzz_corrupted_save_buffers();
    test_input_router();
    printf("M4_RUNTIME_FUZZ PASS: save_crc_ab=1 faults=5 corrupt=4000 router_presets_escape_autokey=1\n");
    return 0;
}
