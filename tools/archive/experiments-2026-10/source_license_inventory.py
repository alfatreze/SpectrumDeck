#!/usr/bin/env python3
"""Record source header evidence; never infer a grant from absent notices."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = 'e1c5b61163b1cc8e4bc75421dc0a64921548ec5b'


def main():
    inherited = set(subprocess.check_output(
        ['git', 'ls-tree', '-r', '--name-only', UPSTREAM], cwd=ROOT, text=True).splitlines())
    records = []
    for path in sorted((ROOT / 'src').rglob('*')):
        if not path.is_file() or any(part in {'db', 'incremental_db', 'output_files', '__pycache__'}
                                     for part in path.relative_to(ROOT).parts):
            continue
        if path.suffix not in {'.v', '.sv', '.vhd', '.c', '.h', '.S', '.ld', '.tcl', '.mif', '.qip', '.qsf', '.qpf', '.sdc', '.qdf'}:
            continue
        relative = str(path.relative_to(ROOT))
        header = '\n'.join(path.read_text(errors='replace').splitlines()[:100])
        if 'Software License Agreement' in header and 'Analogue' in header:
            license_id = 'LicenseRef-Analogue-APF'
        elif re.search(r'non-commercial', header, re.I):
            license_id = 'LicenseRef-Noncommercial-Keyboard'
        elif 'Lesser GNU General Public License' in header:
            license_id = 'LGPL-3.0-or-later'
        elif re.search(r'GNU General Public License', header):
            license_id = 'GPL-2.0-or-later' if re.search(r'version 2', header) else 'GPL-3.0-or-later'
        elif 'Intel' in header and re.search(r'License|licens', header):
            license_id = 'LicenseRef-Intel-IP'
        elif 'Altera' in header and re.search(r'License|licens', header):
            license_id = 'LicenseRef-Altera-IP'
        elif 'MIT License' in header or 'SPDX-License-Identifier: MIT' in header:
            license_id = 'MIT'
        elif 'Permission to use, copy, modify, and/or distribute' in header:
            license_id = 'ISC'
        elif re.search(r'Redistribution and use in source and synthe', header, re.I):
            license_id = 'LicenseRef-Permissive-InFile'
        elif relative in inherited:
            license_id = 'LicenseRef-Upstream-Unspecified'
        else:
            license_id = 'MIT-original-SpectrumDeck'
        evidence = [line.strip() for line in header.splitlines()
                    if re.search(r'copyright|license|licence|non-commercial|GNU General|redistribution', line, re.I)]
        records.append({'path': relative, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                        'inheritedAtPinnedCommit': relative in inherited, 'classification': license_id,
                        'headerEvidence': evidence[:12]})
    result = {'upstreamCommit': UPSTREAM, 'auditDate': '2026-10-11',
              'scope': 'source tree header evidence; absent upstream notices unresolved; not a combined-artifact license opinion',
              'files': records}
    (ROOT / 'SOURCE_LICENSE_INVENTORY.json').write_text(json.dumps(result, indent=2) + '\n')
    print(f'Recorded {len(records)} source inputs; unresolved: ' +
          str(sum(r['classification'] == 'LicenseRef-Upstream-Unspecified' for r in records)))


if __name__ == '__main__':
    main()
