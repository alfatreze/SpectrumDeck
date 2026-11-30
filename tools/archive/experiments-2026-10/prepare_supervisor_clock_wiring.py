#!/usr/bin/env python3
"""Prepare an isolated supervisor PLL wiring draft, never a build/release."""
import difflib
import hashlib
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def migrate(raw):
    # Exact anchors preserve guest enables/video, APF files and CRLF bytes.
    changes = [
        (b'wire\t  clk_sys, clk_56;', b'wire\t  clk_sys, clk_56, clk_supervisor;'),
        (b'mf_pllbase mp1 (', b'spectrumdeck_main_pll mp1 ('),
        (b'.outclk_1       ( clk_56),', b'.outclk_1       ( clk_56),\r\n    .outclk_2       ( clk_supervisor),'),
        (b'supervisor_release(.clk(ce_7mp)', b'supervisor_release(.clk(clk_pico)'),
        (b'wire clk_pico=ce_7mp;', b'wire clk_pico=clk_supervisor;'),
        (b'.dst_clk(ce_7mp)', b'.dst_clk(clk_pico)'),
        (b'(ce_7mp),//clk_sys),', b'(clk_pico),//clk_sys),'),
        (b'always @(posedge ce_7mp or negedge pico_reset_n)', b'always @(posedge clk_pico or negedge pico_reset_n)'),
        (b'// IOCTL consumes this registered read port on ce_7mp.', b'// IOCTL consumes this registered read port on clk_pico.'),
    ]
    for old, new in changes:
        if raw.count(old) != 1:
            raise ValueError('Expected one migration anchor: ' + old.decode())
        raw = raw.replace(old, new)
    if raw.count(b'always @(posedge ce_7mp)') != 1:
        raise ValueError('Expected exactly the retained guest/video presentation clock')
    if raw.count(b'ce_7mp    <= !counter[3] & !counter[2:0];') != 1:
        raise ValueError('Guest divider changed')
    if raw.count(b'wire ce_sys = ce_7mp | (mode512 & ce_7mn);') != 1:
        raise ValueError('Guest enable changed')
    return raw


def main():
    source = ROOT / 'src/fpga/core/core_top.sv'
    raw = source.read_bytes()
    migrated = migrate(raw)
    # Fail closed on a missing/duplicate anchor, rather than silently migrating
    # only part of the island after a later source change.
    target = b'wire clk_pico=ce_7mp;'
    for bad in (raw.replace(target, b'wire clk_pico=other;'), raw + b'\r\n' + target):
        try:
            migrate(bad)
        except ValueError:
            pass
        else:
            raise RuntimeError('Migration anchor guard failed')
    dest = Path(tempfile.mkdtemp(prefix='supervisor-clock-wiring-', dir=ROOT / 'build'))
    (dest / 'core_top.sv').write_bytes(migrated)
    diff = ''.join(difflib.unified_diff(raw.decode().splitlines(True), migrated.decode().splitlines(True),
                                      fromfile='production/core_top.sv', tofile='candidate/core_top.sv'))
    (dest / 'wiring.patch').write_text(diff)
    if source.read_bytes() != raw:
        raise RuntimeError('Production source changed')
    report = {
        'state': 'prepared-wiring-only', 'candidateDirectory': str(dest),
        'productionSHA256': sha(raw), 'candidateSHA256': sha(migrated),
        'toolSHA256': sha(Path(__file__).read_bytes()), 'productionUnchanged': True,
        'negativeGuards': ['missing clock alias', 'duplicated clock alias'],
        'retained': ['ce_7mp divider and guest enable', 'guest/video presentation edge',
                     'APF source files', 'fast-clock ROM', 'production 16KiB allocation', 'all timing constraints'],
        'migrated': ['CPU/ready/RAM/MMIO through clk_pico alias', 'supervisor reset release',
                     'controller mailbox destination', 'bridge mailbox supervisor interface', 'IOCTL FSM'],
        'remainingGates': ['Review generated PLL output/QIP against installed device/tool',
                           'Integrate IP into a fresh complete immutable export',
                           'Audit PLL clock names and all actual clock consumers',
                           'Actual IOCTL/bridge/reset and native firmware tests',
                           'Map/fitted ordinary timing at all corners and external/Pocket qualification'],
        'qualification': 'Incomplete wiring draft; not a synthesis candidate, bitstream or production change',
    }
    (dest / 'review.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
