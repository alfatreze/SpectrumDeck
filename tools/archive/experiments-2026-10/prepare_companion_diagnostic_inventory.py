#!/usr/bin/env python3
"""Hash planned diagnostic inputs without exporting a build or changing a core.

This is an extraction worksheet, not a resolved Quartus dependency manifest.
Frozen-candidate provenance is verified before writing the worksheet.
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(candidate):
    manifest_path = candidate / 'build/quartus-input-manifest.json'
    manifest = json.loads(manifest_path.read_text())['sourceSHA256']
    for name, expected in manifest.items():
        if sha(candidate / name) != expected:
            raise ValueError(f'Frozen candidate drift: {name}')
    groups = {
        'retain-apf-unmodified': [n for n in manifest if n.startswith('src/fpga/apf/')],
        'retain-generated-pll': [n for n in manifest if n.startswith('src/fpga/core/spectrumdeck_main_pll/')],
        'retain-supervisor-primitives': [
            'src/fpga/core/picovr32/picorv32.v', 'src/fpga/core/sprom.v',
            'src/fpga/core/spram.v', 'src/fpga/core/reset_release.sv',
            'src/fpga/core/cdc_mailbox.sv', 'src/fpga/core/bridge_mailboxes.sv',
            'src/fpga/core/controller_snapshot.sv', 'src/fpga/core/core_bridge_cmd.v',
            'src/fpga/core/supervisor_osd_port.sv',
        ],
        'review-osd-ip-and-initializer': [
            'src/fpga/core/osdram.v', 'src/fpga/core/osdram.qip',
            'src/fpga/keyboard.mif',
        ],
        'firmware-library-inputs-not-integrated': [n for n in manifest if n.startswith('src/companion/')],
        'context-only-do-not-copy-whole': [
            'src/fpga/core/core_top.sv', 'src/fpga/core/core_constraints.sdc',
            'src/fpga/ap_core.qsf', 'src/firmware/main.c',
        ],
    }
    for group, names in groups.items():
        if not names:
            raise ValueError(f'Missing planned source group: {group}')
        for name in names:
            if name not in manifest:
                raise ValueError(f'Unmanifested planned source: {name}')
    return {
        'state': 'extraction-inventory-only-not-buildable',
        'candidate': str(candidate),
        'verifiedCandidateInputs': len(manifest),
        'candidateManifestSHA256': sha(manifest_path),
        'toolSHA256': sha(Path(__file__)),
        'groups': {g: {n: manifest[n] for n in sorted(names)} for g, names in groups.items()},
        'licensePolicy': 'Retain file headers and NOTICE/SOURCE_PROJECTS obligations; grouping grants no relicensing rights.',
        'unresolved': [
            'New core_top and source/QIP closure; do not import Spectrum guest dependencies.',
            'Standalone raster and pixel/90-degree clock contract; current OSD is 256x128 bits, not a 320x240 framebuffer.',
            'Catalog callback is synchronous bool: pending APF reads currently become terminal SD_CAT_IO; mount/read continuation must be explicit.',
            'Actual APF filename/open/read adapter, bridge endian/buffer ownership and timeout/drain behavior.',
            'Native firmware has guest MMIO dependencies; diagnostic firmware entry point and measured ROM/RAM/stack required.',
            'Filename RAM currently has fast-domain port B; any migration needs registered latency and ownership proof.',
            'Independent safe external pin tie-offs and silent I2S source from reviewed template.',
            'Target-specific ordinary constraints and effective bounded mailbox exceptions, then map/fit/device gates.',
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Preserve existing inventory; choose a new output path')
    result = inventory(args.candidate.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(f"Verified {result['verifiedCandidateInputs']} inputs; extraction remains unqualified")


if __name__ == '__main__':
    main()
