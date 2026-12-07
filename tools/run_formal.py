#!/usr/bin/env python3
"""Run SpectrumDeck SymbiYosys formal proofs, covers, and mutant kills."""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORMAL_DIR = ROOT / 'tests/formal'
WORK_ROOT = ROOT / 'build/formal'


def run_sby(sby_dir, sby_file, task, work_name):
    work = WORK_ROOT / work_name
    work.parent.mkdir(parents=True, exist_ok=True)
    rel_work = Path('../../../build/formal') / work_name
    res = subprocess.run(
        ['sby', '-f', '-d', str(rel_work), sby_file, task],
        cwd=sby_dir,
        capture_output=True,
        text=True,
        timeout=600,
    )
    return res.returncode, res.stdout + res.stderr


def run_mutant_file(src_rel, target_old, target_new, sby_dir, sby_file, task, work_name,
                    extra_files=()):
    """Create a mutated work copy under build/formal/mutants/ and assert sby FAILS."""
    mdir = WORK_ROOT / 'mutants' / work_name
    if mdir.exists():
        shutil.rmtree(mdir)
    mdir.mkdir(parents=True, exist_ok=True)

    # Copy all files from sby_dir plus the mutated RTL file locally
    for item in Path(sby_dir).iterdir():
        if item.is_file():
            shutil.copy2(item, mdir / item.name)
    for ef in extra_files:
        src_p = (Path(sby_dir) / ef).resolve()
        shutil.copy2(src_p, mdir / src_p.name)

    rtl_src = (ROOT / src_rel).read_text()
    assert target_old in rtl_src, f'Mutant anchor not found in {src_rel}: {target_old!r}'
    (mdir / Path(src_rel).name).write_text(rtl_src.replace(target_old, target_new, 1))

    # Rewrite relative ../../../src/fpga/core/<name> or ../<dir>/<name> references inside .sby to local filename
    sby_txt = (mdir / sby_file).read_text()
    for ef in [src_rel, *extra_files]:
        name = Path(ef).name
        sby_txt = sby_txt.replace(ef, name)
        sby_txt = sby_txt.replace(f'../../../src/fpga/core/{name}', name)
        sby_txt = sby_txt.replace(f'../../../{src_rel}', name)
    (mdir / sby_file).write_text(sby_txt)

    rel_work = Path('../..') / f'{work_name}_out'
    res = subprocess.run(
        ['sby', '-f', '-d', str(rel_work), sby_file, task],
        cwd=mdir,
        capture_output=True,
        text=True,
        timeout=300,
    )
    return res.returncode != 0


def run_bmc():
    proofs = 0
    covers = 0
    mutants = 0

    for name, sby_file in [
        ('cdc_mailbox', 'cdc_mailbox.sby'),
        ('companion_slot_router', 'companion_slot_router.sby'),
        ('m4_save_cdc', 'm4_save_cdc.sby'),
        ('savestate_cdc', 'savestate_cdc.sby'),
    ]:
        rc, out = run_sby(FORMAL_DIR / name, sby_file, 'bmc', f'{name}_bmc')
        if rc != 0:
            print(out)
            raise RuntimeError(f'{name} bmc failed')
        proofs += 1
        rc, out = run_sby(FORMAL_DIR / name, sby_file, 'cover', f'{name}_cover')
        if rc != 0:
            print(out)
            raise RuntimeError(f'{name} cover failed')
        covers += 1

    killed = run_mutant_file(
        'src/fpga/core/cdc_mailbox.sv',
        'if (settle == 2) begin',
        'if (settle == 0) begin',
        FORMAL_DIR / 'cdc_mailbox',
        'cdc_mailbox.sby',
        'bmc',
        'cdc_mailbox_skip_settle',
    )
    if not killed:
        raise RuntimeError('cdc_mailbox mutant (skip settle) survived!')
    mutants += 1

    killed = run_mutant_file(
        'src/fpga/core/companion_slot_update_router.sv',
        'assign native_valid=update_valid && !catalog;',
        'assign native_valid=update_valid;',
        FORMAL_DIR / 'companion_slot_router',
        'companion_slot_router.sby',
        'bmc',
        'companion_slot_router_leak_catalog',
        extra_files=(
            '../../../src/fpga/core/cdc_mailbox.sv',
            '../cdc_mailbox/cdc_mailbox_formal.svh',
            '../../../src/fpga/core/companion_update_event_channel.sv',
        ),
    )
    if not killed:
        raise RuntimeError('companion_slot_router mutant (leak catalog to native) survived!')
    mutants += 1

    killed = run_mutant_file(
        'src/fpga/core/sd_savestate_engine.sv',
        '                           pause_z80 && !rom_load && !snap_reset && !tape_req;',
        '                           !rom_load && !snap_reset && !tape_req;',
        FORMAL_DIR / 'savestate_cdc',
        'savestate_cdc.sby',
        'bmc',
        'savestate_cdc_no_pause_guard',
        extra_files=(
            '../../../src/fpga/apf/common.v',
            '../m4_save_cdc/bram_stub.sv',
            '../../../src/fpga/core/reset_release.sv',
            '../reset_release/reset_release_formal.svh',
            '../../../src/fpga/core/cdc_mailbox.sv',
            '../cdc_mailbox/cdc_mailbox_formal.svh',
        ),
    )
    if not killed:
        raise RuntimeError('sd_savestate_engine mutant (drop pause_z80 guard) survived!')
    mutants += 1

    return proofs, covers, mutants


def run_prove():
    proofs = 0
    covers = 0
    mutants = 0

    for name, sby_file, has_prove, has_cover in [
        ('ce_cadence', 'ce_cadence.sby', True, True),
        ('reset_release', 'reset_release.sby', True, True),
        ('companion_broker', 'companion_broker.sby', True, True),
        ('companion_guest_hold', 'companion_guest_hold.sby', True, True),
        ('sd_sram_gfx', 'sd_sram_gfx.sby', True, True),
    ]:
        if has_prove:
            rc, out = run_sby(FORMAL_DIR / name, sby_file, 'prove', f'{name}_prove')
            if rc != 0:
                print(out)
                raise RuntimeError(f'{name} prove failed')
            proofs += 1
        if has_cover:
            rc, out = run_sby(FORMAL_DIR / name, sby_file, 'cover', f'{name}_cover')
            if rc != 0:
                print(out)
                raise RuntimeError(f'{name} cover failed')
            covers += 1

    # ce_cadence mutants (built-in tasks)
    for task in ('mutant_turbo0', 'mutant_nocenpol'):
        rc, _ = run_sby(FORMAL_DIR / 'ce_cadence', 'ce_cadence.sby', task, f'ce_cadence_{task}')
        if rc == 0:
            raise RuntimeError(f'ce_cadence {task} survived!')
        mutants += 1

    # reset_release mutant (2-stage instead of 3-stage)
    if not run_mutant_file(
        'src/fpga/core/reset_release.sv',
        'assign reset_n = release_pipe[2];',
        'assign reset_n = release_pipe[1];',
        FORMAL_DIR / 'reset_release',
        'reset_release.sby',
        'prove',
        'reset_release_2stage',
    ):
        raise RuntimeError('reset_release 2-stage mutant survived!')
    mutants += 1

    # companion_broker mutant (drop !legacy_busy guard)
    if not run_mutant_file(
        'src/fpga/core/companion_command_broker.sv',
        'else if(companion_offer && !legacy_busy)begin',
        'else if(companion_offer)begin',
        FORMAL_DIR / 'companion_broker',
        'companion_broker.sby',
        'prove',
        'companion_broker_no_legacy_guard',
        extra_files=('../../../src/fpga/core/companion_legacy_command_adapter.sv',),
    ):
        raise RuntimeError('companion_broker legacy_busy mutant survived!')
    mutants += 1

    # companion_guest_hold mutant (drop transport_idle check on commit)
    if not run_mutant_file(
        'src/fpga/core/companion_guest_launch_control.sv',
        'verified==3\'b111 && transport_idle',
        'verified==3\'b111',
        FORMAL_DIR / 'companion_guest_hold',
        'companion_guest_hold.sby',
        'prove',
        'companion_guest_hold_no_transport_idle',
        extra_files=(
            '../../../src/fpga/core/companion_guest_launch_bus.sv',
            '../../../src/fpga/core/reset_release.sv',
            '../reset_release/reset_release_formal.svh',
        ),
    ):
        raise RuntimeError('companion_guest_hold transport_idle mutant survived!')
    mutants += 1

    # sd_sram_gfx mutant (drop front-buffer write immunity guard)
    if not run_mutant_file(
        'src/fpga/core/sd_sram_ctrl.sv',
        'if (draw_we && is_front_word(front_buf_sel, draw_addr)) begin',
        'if (1\'b0 && draw_we && is_front_word(front_buf_sel, draw_addr)) begin',
        FORMAL_DIR / 'sd_sram_gfx',
        'sd_sram_gfx.sby',
        'prove',
        'sd_sram_ctrl_no_front_guard',
    ):
        raise RuntimeError('sd_sram_ctrl front-buffer write guard mutant survived!')
    mutants += 1

    return proofs, covers, mutants


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--mode', choices=['bmc', 'prove', 'all'], default='all')
    args = ap.parse_args()

    try:
        WORK_ROOT.mkdir(parents=True, exist_ok=True)
        b_p = b_c = b_m = 0
        p_p = p_c = p_m = 0
        if args.mode in ('bmc', 'all'):
            b_p, b_c, b_m = run_bmc()
        if args.mode in ('prove', 'all'):
            p_p, p_c, p_m = run_prove()
        print(
            f'OK: {p_p} unbounded proof(s), {b_p} bounded proof(s), '
            f'{p_c + b_c} cover(s) passed; {p_m + b_m}/{p_m + b_m} mutants killed'
        )
        return 0
    except Exception as exc:
        print(f'FAIL: {exc}')
        return 1


if __name__ == '__main__':
    sys.exit(main())
