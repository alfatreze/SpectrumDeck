#!/usr/bin/env python3
"""Verify the QSF-only repair against preserved V1, without pretending QSF is Tcl."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    records = []
    for version, evidence in [('v1', 'project-export-results.json'), ('v2', 'project-export-v2-results.json')]:
        base = ROOT / ('build/diagnostic-export-' + version)
        record = json.loads((ROOT / 'research/companion/diagnostic-target' / evidence).read_text())
        for name, digest in record['exportSHA256'].items():
            assert sha(base / name) == digest, name
        records.append(record)
    old, new = records
    changed = sorted(name for name in old['exportSHA256'] if old['exportSHA256'][name] != new['exportSHA256'][name])
    assert changed == ['project/diagnostic.qsf', 'project/diagnostic/pins.qsf'], changed
    old_qsf = (ROOT / 'build/diagnostic-export-v1/project/diagnostic.qsf').read_text()
    expected = re.sub(r'-to \{([^}]+)\}', r'-to \1', old_qsf)
    expected = re.sub(r'(-name (?:QIP_FILE|VERILOG_FILE|SYSTEMVERILOG_FILE)) \{([^}]+)\}', r'\1 "\2"', expected)
    expected = expected.replace('Tcl-braced targets', 'Quartus QSF targets (inherited bare names)')
    actual = (ROOT / 'build/diagnostic-export-v2/project/diagnostic.qsf').read_text()
    assert actual == expected
    exporter = ROOT / 'tools/export_diagnostic_project.py'
    if sha(exporter) != new['toolSHA256']:
        exporter = ROOT / 'build/diagnostic-map-launch-v2/exporter-at-run.py'
    assert sha(exporter) == new['toolSHA256']
    assert old['configuration'] == new['configuration']
    result = {'state': 'passed-QSF-only-export-repair', 'changedFiles': changed,
              'newExportEvidenceSHA256': sha(ROOT / 'research/companion/diagnostic-target/project-export-v2-results.json'),
              'testSHA256': sha(Path(__file__)),
              'limits': 'Exact frozen-tree/inverse-format comparison only; actual Quartus import and effective assignments remain required. Plain Tcl source is not a QSF parser.'}
    (ROOT / 'research/companion/diagnostic-target/project-export-v2-policy-results.json').write_text(json.dumps(result, indent=2) + '\n')
    print('PASS: only two QSF files changed; all RTL/IP/ROM/font/package bytes preserved')

if __name__ == '__main__':
    main()
