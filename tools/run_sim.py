#!/usr/bin/env python3
"""Run dual-simulator (Verilator + Icarus 4-state) supervisor + APF Protocol Monitor + mutants."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RTL_FILES = [
    'src/fpga/apf/common.v',
    'tests/sim/sim_mf_datatable.v',
    'src/fpga/core/reset_release.sv',
    'src/fpga/core/cdc_mailbox.sv',
    'src/fpga/core/bridge_mailboxes.sv',
    'src/fpga/core/supervisor_mmio.sv',
    'src/fpga/core/audio_control_cdc.sv',
    'src/fpga/core/companion_command_broker.sv',
    'src/fpga/core/companion_command_mailbox.sv',
    'src/fpga/core/companion_payload_buffer.sv',
    'src/fpga/core/companion_payload_mailbox.sv',
    'src/fpga/core/companion_payload_reader.sv',
    'src/fpga/core/companion_transport_control.sv',
    'src/fpga/core/companion_supervisor_adapter.sv',
    'src/fpga/core/companion_diagnostic_bus.sv',
    'src/fpga/core/companion_diagnostic_pad.sv',
    'src/fpga/core/companion_millisecond_clock.sv',
    'src/fpga/core/companion_guest_launch_control.sv',
    'src/fpga/core/companion_guest_launch_bus.sv',
    'src/fpga/core/companion_legacy_command_adapter.sv',
    'src/fpga/core/companion_native_ioctl_bus.sv',
    'src/fpga/core/companion_native_integration_island.sv',
    'src/fpga/core/companion_update_event_channel.sv',
    'src/fpga/core/companion_slot_update_router.sv',
    'src/fpga/core/sprom.v',
    'src/fpga/core/spram.v',
    'src/fpga/core/picovr32/picorv32.v',
    'src/fpga/core/core_bridge_cmd.v',
    'tests/sim/apf_protocol_monitor.sv',
    'tests/sim/tb_supervisor_apf_system.sv',
]


GFX_RTL_FILES = [
    'src/fpga/apf/common.v',
    'src/fpga/core/reset_release.sv',
    'src/fpga/core/sd_sram_ctrl.sv',
    'src/fpga/core/sd_draw_engine.sv',
    'src/fpga/core/sd_scanout.sv',
    'src/fpga/core/sd_compositor.sv',
    'src/fpga/core/sd_gfx_subsystem.sv',
    'tests/sim/tb_sd_gfx_subsystem.sv',
]

M3_RTL_FILES = [
    'src/fpga/apf/common.v',
    'tests/sim/sim_mf_datatable.v',
    'src/fpga/core/reset_release.sv',
    'src/fpga/core/cdc_mailbox.sv',
    'src/fpga/core/bridge_mailboxes.sv',
    'src/fpga/core/core_bridge_cmd.v',
    'src/fpga/core/snap_loader.sv',
    'src/fpga/core/ym2149.sv',
    'src/fpga/core/turbosound.sv',
    'src/fpga/core/tape.sv',
    'src/fpga/core/wd1793.sv',
    'src/fpga/core/jt12/jt03.v',
    'src/fpga/core/jt12/jt12_top.v',
    'src/fpga/core/jt12/jt03_acc.v',
    'src/fpga/core/jt12/jt12_single_acc.v',
    'src/fpga/core/jt12/jt12_eg.v',
    'src/fpga/core/jt12/jt12_eg_cnt.v',
    'src/fpga/core/jt12/jt12_eg_comb.v',
    'src/fpga/core/jt12/jt12_eg_step.v',
    'src/fpga/core/jt12/jt12_eg_pure.v',
    'src/fpga/core/jt12/jt12_eg_final.v',
    'src/fpga/core/jt12/jt12_eg_ctrl.v',
    'src/fpga/core/jt12/jt12_exprom.v',
    'src/fpga/core/jt12/jt12_kon.v',
    'src/fpga/core/jt12/jt12_lfo.v',
    'src/fpga/core/jt12/jt12_limitamp.v',
    'src/fpga/core/jt12/jt12_mmr.v',
    'src/fpga/core/jt12/jt12_div.v',
    'src/fpga/core/jt12/jt12_mod.v',
    'src/fpga/core/jt12/jt12_op.v',
    'src/fpga/core/jt12/jt12_csr.v',
    'src/fpga/core/jt12/jt12_pg.v',
    'src/fpga/core/jt12/jt12_pg_inc.v',
    'src/fpga/core/jt12/jt12_pg_dt.v',
    'src/fpga/core/jt12/jt12_pg_sum.v',
    'src/fpga/core/jt12/jt12_pg_comb.v',
    'src/fpga/core/jt12/jt12_pm.v',
    'src/fpga/core/jt12/jt12_logsin.v',
    'src/fpga/core/jt12/jt12_reg.v',
    'src/fpga/core/jt12/jt12_sh.v',
    'src/fpga/core/jt12/jt12_sh_rst.v',
    'src/fpga/core/jt12/jt12_sh24.v',
    'src/fpga/core/jt12/jt12_sumch.v',
    'src/fpga/core/jt12/jt12_timers.v',
    'tests/sim/tzxplayer_stub.v',
    'tests/sim/tb_m3_tier2_accuracy.sv',
]

M3_AUX_FILES = [
    'src/fpga/core/jt12/jt12_mmr_sim.vh',
    'src/fpga/core/jt12/lfo_sh1_lut.hex',
    'src/fpga/core/jt12/lfo_sh2_lut.hex',
]

M4_RTL_FILES = [
    'src/fpga/apf/common.v',
    'src/fpga/core/m4_save_bram.sv',
    'tests/sim/tb_m4_persistence_input.sv',
]

AUDIO_FX_RTL_FILES = [
    'src/fpga/core/sd_audio_fx.sv',
    'tests/sim/tb_sd_audio_fx.sv',
]

SAVESTATE_RTL_FILES = [
    'src/fpga/apf/common.v',
    'src/fpga/core/reset_release.sv',
    'src/fpga/core/cdc_mailbox.sv',
    'src/fpga/core/sd_savestate_engine.sv',
    'tests/sim/tb_sd_savestate.sv',
]

VIDEO_FX_RTL_FILES = [
    'src/fpga/core/sd_video_fx.sv',
    'tests/sim/tb_sd_video_fx.sv',
]


def stage_dir(work, mutations=None, rtl_files=RTL_FILES):
    mutations = mutations or {}
    staged = []
    for rel in rtl_files:
        src = ROOT / rel
        dst = work / src.name
        text = src.read_text(errors='replace')
        if rel in mutations:
            old, new = mutations[rel]
            assert old in text, f'Mutant anchor missing in {rel}: {old!r}'
            text = text.replace(old, new, 1)
        dst.write_text(text)
        staged.append(dst.name)
    if rtl_files is RTL_FILES:
        shutil.copyfile(ROOT / 'src/firmware/firmware.hex', work / 'firmware.hex')
    elif rtl_files is M3_RTL_FILES:
        for aux in M3_AUX_FILES:
            src = ROOT / aux
            shutil.copyfile(src, work / src.name)
    return staged


def run_verilator(work, staged, extra_flags=(), top='tb_supervisor_apf_system'):
    cmd = [
        'verilator', '--binary', '--timing', '-Wno-fatal', *extra_flags,
        '--top-module', top,
        '--Mdir', str(work / 'obj'),
        *staged,
    ]
    c = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=180)
    if c.returncode != 0:
        return c.returncode, c.stdout + c.stderr
    r = subprocess.run([str(work / f'obj/V{top}')],
                       cwd=work, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def run_icarus(work, staged, extra_flags=(), top='tb_supervisor_apf_system'):
    cmd = [
        'iverilog', '-g2012', '-DICARUS_4STATE', *extra_flags,
        '-s', top, '-o', str(work / 'sim.vvp'),
        *staged,
    ]
    c = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=60)
    if c.returncode != 0:
        return c.returncode, c.stdout + c.stderr
    r = subprocess.run(['vvp', str(work / 'sim.vvp')],
                       cwd=work, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def main():
    # Stage in /tmp because Verilator rejects workspace paths containing spaces.
    with tempfile.TemporaryDirectory(prefix='sd_sim_verilator_') as td:
        w = Path(td)
        staged = stage_dir(w)
        rc, out = run_verilator(w, staged)
        if rc != 0 or 'SIM PASS:' not in out:
            print(out)
            print('FAIL: Verilator supervisor/APF simulation failed')
            return 1
        verilator_line = next(l for l in out.splitlines() if 'SIM PASS:' in l)

    with tempfile.TemporaryDirectory(prefix='sd_sim_icarus_') as td:
        w = Path(td)
        staged = stage_dir(w)
        rc, out = run_icarus(w, staged)
        if rc != 0 or 'SIM PASS:' not in out:
            print(out)
            print('FAIL: Icarus 4-state supervisor/APF simulation failed')
            return 1

    # Mutant 1: KB-001/KB-255 wrong-base write (0xF8000020 instead of 0xF8002000) must be caught by Verilator monitor
    with tempfile.TemporaryDirectory(prefix='sd_sim_mut1_') as td:
        w = Path(td)
        staged = stage_dir(w)
        rc, _ = run_verilator(w, staged, extra_flags=('-DMUTANT_WRONG_BASE',))
        if rc == 0:
            print('FAIL: wrong-base datatable mutant survived in Verilator!')
            return 1

    # Mutant 2: missing controls_valid reset in audio_control_cdc (4-state X-propagation) must be caught by Icarus 4-state
    with tempfile.TemporaryDirectory(prefix='sd_sim_mut2_') as td:
        w = Path(td)
        staged = stage_dir(w, mutations={
            'src/fpga/core/audio_control_cdc.sv': (
                'if (!audio_reset_n) begin audio_controls <= 0; controls_valid <= 0; end',
                'if (!audio_reset_n) begin audio_controls <= 0; end',
            ),
        })
        rc, _ = run_icarus(w, staged)
        if rc == 0:
            print('FAIL: uninitialized audio_control_cdc controls_valid X-prop mutant survived in Icarus 4-state!')
            return 1

    # M2: Full 320x240 SRAM graphics subsystem (Verilator + Icarus 4-state + KB-014 mutant)
    with tempfile.TemporaryDirectory(prefix='sd_gfx_verilator_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=GFX_RTL_FILES)
        rc, out = run_verilator(w, staged, top='tb_sd_gfx_subsystem')
        if rc != 0 or 'GFX_SIM PASS:' not in out:
            print(out)
            print('FAIL: Verilator sd_gfx_subsystem simulation failed')
            return 1
        gfx_line = next(l for l in out.splitlines() if 'GFX_SIM PASS:' in l)

    with tempfile.TemporaryDirectory(prefix='sd_gfx_icarus_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=GFX_RTL_FILES)
        rc, out = run_icarus(w, staged, top='tb_sd_gfx_subsystem')
        if rc != 0 or 'GFX_SIM PASS:' not in out:
            print(out)
            print('FAIL: Icarus 4-state sd_gfx_subsystem simulation failed')
            return 1

    # Mutant 3: drop KB-014 zero-outside-DE guard in sd_compositor
    with tempfile.TemporaryDirectory(prefix='sd_gfx_mut3_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=GFX_RTL_FILES, mutations={
            'src/fpga/core/sd_compositor.sv': (
                'if (!de_d1) begin\n                comp_rgb <= 24\'d0;',
                'if (1\'b0 && !de_d1) begin\n                comp_rgb <= 24\'d0;',
            ),
        })
        rc, _ = run_verilator(w, staged, top='tb_sd_gfx_subsystem')
        if rc == 0:
            print('FAIL: sd_compositor KB-014 zero-outside-DE mutant survived in Verilator!')
            return 1

    # M3 Phase 1: Tier 2 upstream MiSTer accuracy backports (Verilator + Icarus 4-state)
    with tempfile.TemporaryDirectory(prefix='sd_m3_verilator_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=M3_RTL_FILES)
        rc, out = run_verilator(w, staged, extra_flags=('-Wno-PARAMNODEFAULT',), top='tb_m3_tier2_accuracy')
        if rc != 0 or 'M3_TIER2_SIM PASS:' not in out:
            print(out)
            print('FAIL: Verilator M3 Tier 2 accuracy simulation failed')
            return 1
        m3_line = next(l for l in out.splitlines() if 'M3_TIER2_SIM PASS:' in l)

    with tempfile.TemporaryDirectory(prefix='sd_m3_xinit_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=M3_RTL_FILES)
        rc, out = run_verilator(
            w, staged,
            extra_flags=('-Wno-PARAMNODEFAULT', '--x-initial', 'unique', '--x-assign', 'unique'),
            top='tb_m3_tier2_accuracy',
        )
        if rc != 0 or 'M3_TIER2_SIM PASS:' not in out:
            print(out)
            print('FAIL: Verilator M3 Tier 2 (--x-initial unique) simulation failed')
            return 1

    # Mutant 4: revert ym2149 Port B read fix (IOB_in -> IOA_in) must be caught by tb_m3_tier2_accuracy
    with tempfile.TemporaryDirectory(prefix='sd_m3_mut4_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=M3_RTL_FILES, mutations={
            'src/fpga/core/ym2149.sv': (
                '15: dout = ymreg[7][7] ? ymreg[15] & IOB_in : IOB_in;',
                '15: dout = ymreg[7][7] ? ymreg[15] & IOA_in : IOA_in;',
            ),
        })
        rc, _ = run_verilator(w, staged, extra_flags=('-Wno-PARAMNODEFAULT',), top='tb_m3_tier2_accuracy')
        if rc == 0:
            print('FAIL: ym2149 Port B read mutant survived in Verilator!')
            return 1

    # M4 Phase 4A: 16 KiB nonvolatile A/B save BRAM (KB-001/002/004/008/009/255) + Single Input Owner
    with tempfile.TemporaryDirectory(prefix='sd_m4_verilator_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=M4_RTL_FILES)
        rc, out = run_verilator(w, staged, top='tb_m4_persistence_input')
        if rc != 0 or 'M4_PERSIST_SIM PASS:' not in out:
            print(out)
            print('FAIL: Verilator M4 persistence/input simulation failed')
            return 1
        m4_line = next(l for l in out.splitlines() if 'M4_PERSIST_SIM PASS:' in l)

    with tempfile.TemporaryDirectory(prefix='sd_m4_icarus_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=M4_RTL_FILES)
        rc, out = run_icarus(w, staged, top='tb_m4_persistence_input')
        if rc != 0 or 'M4_PERSIST_SIM PASS:' not in out:
            print(out)
            print('FAIL: Icarus 4-state M4 persistence/input simulation failed')
            return 1

    # Mutant 5 (M4-A): break KB-008 1-word-lag save_rd_addr pipeline -> must fail bridge flush check
    with tempfile.TemporaryDirectory(prefix='sd_m4_mut5_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=M4_RTL_FILES, mutations={
            'src/fpga/core/m4_save_bram.sv': (
                'save_rd_addr <= bridge_addr[13:2];',
                'save_rd_addr <= 12\'d0;',
            ),
        })
        rc, _ = run_verilator(w, staged, top='tb_m4_persistence_input')
        if rc == 0:
            print('FAIL: m4_save_bram KB-008 read pipeline mutant survived in Verilator!')
            return 1

    # Mutant 6 (M4-B): write datatable before dataslot_allcomplete -> must fail KB-002 check
    with tempfile.TemporaryDirectory(prefix='sd_m4_mut6_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=M4_RTL_FILES, mutations={
            'src/fpga/core/m4_save_bram.sv': (
                'if (!dataslot_allcomplete) begin',
                'if (1\'b0 && !dataslot_allcomplete) begin',
            ),
        })
        rc, _ = run_icarus(w, staged, top='tb_m4_persistence_input')
        if rc == 0:
            print('FAIL: m4_save_bram KB-002 allcomplete gate mutant survived in Icarus 4-state!')
            return 1

    # Audio FX (Off / Warm / Room) Verilator + Icarus 4-state + saturation clamp mutant
    with tempfile.TemporaryDirectory(prefix='sd_audio_fx_verilator_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=AUDIO_FX_RTL_FILES)
        rc, out = run_verilator(w, staged, top='tb_sd_audio_fx')
        if rc != 0 or 'AUDIO_FX_SIM PASS:' not in out:
            print(out)
            print('FAIL: Verilator sd_audio_fx simulation failed')
            return 1
        afx_line = next(l for l in out.splitlines() if 'AUDIO_FX_SIM PASS:' in l)

    with tempfile.TemporaryDirectory(prefix='sd_audio_fx_icarus_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=AUDIO_FX_RTL_FILES)
        rc, out = run_icarus(w, staged, top='tb_sd_audio_fx')
        if rc != 0 or 'AUDIO_FX_SIM PASS:' not in out:
            print(out)
            print('FAIL: Icarus 4-state sd_audio_fx simulation failed')
            return 1

    # Mutant 7: drop saturation clamp on Warm -> must fail overflow/rail check in Verilator
    with tempfile.TemporaryDirectory(prefix='sd_audio_fx_mut7_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=AUDIO_FX_RTL_FILES, mutations={
            'src/fpga/core/sd_audio_fx.sv': (
                'clamp16 = 16\'sd32767;',
                'clamp16 = val[15:0];',
            ),
        })
        rc, _ = run_verilator(w, staged, top='tb_sd_audio_fx')
        if rc == 0:
            print('FAIL: sd_audio_fx saturation clamp mutant survived in Verilator!')
            return 1

    # Save State engine (Capture / APF Read Prefetch / Corrupt Reject / Full Restore)
    with tempfile.TemporaryDirectory(prefix='sd_savestate_verilator_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=SAVESTATE_RTL_FILES)
        rc, out = run_verilator(w, staged, top='tb_sd_savestate')
        if rc != 0 or 'SAVESTATE_SIM PASS:' not in out:
            print(out)
            print('FAIL: Verilator sd_savestate_engine simulation failed')
            return 1
        ss_line = next(l for l in out.splitlines() if 'SAVESTATE_SIM PASS:' in l)

    with tempfile.TemporaryDirectory(prefix='sd_savestate_icarus_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=SAVESTATE_RTL_FILES)
        rc, out = run_icarus(w, staged, top='tb_sd_savestate')
        if rc != 0 or 'SAVESTATE_SIM PASS:' not in out:
            print(out)
            print('FAIL: Icarus 4-state sd_savestate_engine simulation failed')
            return 1

    # Mutant 8: disable SDSS header magic rejection -> corrupt load must fail in Verilator
    with tempfile.TemporaryDirectory(prefix='sd_savestate_mut8_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=SAVESTATE_RTL_FILES, mutations={
            'src/fpga/core/sd_savestate_engine.sv': (
                'if (hdr_magic_tmp != SS_MAGIC_BE ||',
                'if (1\'b0 && hdr_magic_tmp != SS_MAGIC_BE ||',
            ),
        })
        rc, _ = run_verilator(w, staged, top='tb_sd_savestate')
        if rc == 0:
            print('FAIL: sd_savestate_engine corrupt header mutant survived in Verilator!')
            return 1

    # Video FX (16-mode Shared DSP + 2x Scandoubler + KB-014/KB-239 + Bayer RGB565)
    with tempfile.TemporaryDirectory(prefix='sd_video_fx_verilator_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=VIDEO_FX_RTL_FILES)
        rc, out = run_verilator(w, staged, top='tb_sd_video_fx')
        if rc != 0 or 'VIDEO_FX_SIM PASS:' not in out:
            print(out)
            print('FAIL: Verilator sd_video_fx simulation failed')
            return 1
        vfx_line = next(l for l in out.splitlines() if 'VIDEO_FX_SIM PASS:' in l)

    with tempfile.TemporaryDirectory(prefix='sd_video_fx_icarus_') as td:
        w = Path(td)
        staged = stage_dir(w, rtl_files=VIDEO_FX_RTL_FILES)
        rc, out = run_icarus(w, staged, top='tb_sd_video_fx')
        if rc != 0 or 'VIDEO_FX_SIM PASS:' not in out:
            print(out)
            print('FAIL: Icarus 4-state sd_video_fx simulation failed')
            return 1

    print(f'OK: Verilator + Icarus 4-state passed ({verilator_line} | {gfx_line} | {m3_line} | {m4_line} | {afx_line} | {ss_line} | {vfx_line}); 8/8 mutants killed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
