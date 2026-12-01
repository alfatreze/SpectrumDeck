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

    print(f'OK: Verilator + Icarus 4-state passed ({verilator_line} | {gfx_line}); 3/3 mutants killed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
