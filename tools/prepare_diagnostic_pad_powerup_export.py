#!/usr/bin/env python3
"""V10 diagnostic-only explicit LOW startup policy for native PAD counters/key."""
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    evidence = ROOT / 'research/companion/diagnostic-target'
    parent = evidence / 'project-export-v9-results.json'
    prior = json.loads(parent.read_text())
    base = ROOT / 'build/diagnostic-export-v9'
    for n, h in prior['exportSHA256'].items():
        assert sha(base / n) == h, n
    out = ROOT / 'build/diagnostic-export-v10'
    assert not out.exists()
    shutil.copytree(base, out)
    qsf = out / 'project/diagnostic.qsf'
    suffix = '\n# Explicit diagnostic PAD startup model; no APF RTL edit or warm-reset change.\n'
    targets = [f'ipm|{field}*' for field in ['rx_timeout', 'auto_poll_cnt', 'heartbeat_cnt', 'cont1_key']]
    for target in targets:
        suffix += f'set_instance_assignment -name POWER_UP_LEVEL LOW -to {{{target}}}\n'
    qsf.write_bytes(qsf.read_bytes() + suffix.encode())
    hashes = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
    changed = [n for n, h in hashes.items() if prior['exportSHA256'].get(n) != h]
    assert changed == ['project/diagnostic.qsf'], changed
    record = {**prior, 'state': 'explicit-diagnostic-PAD-startup-candidate-not-mapped',
              'parentEvidenceSHA256': sha(parent), 'exportSHA256': hashes, 'changedFiles': changed,
              'padStartupAssignments': targets, 'exactQSFsuffix': suffix,
              'toolSHA256': sha(Path(__file__)),
              'scope': 'Four source field groups only; explicit LOW initialization, no reset or protocol changes. Original APF and all V9 inputs preserved.',
              'gates': ['Map assignment acceptance and actual named PAD counter/key power-up attributes; reject ignored or unbound scopes',
                        'Compare clocks/resources/ordinary paths with V9; native serial tests bind unchanged logic',
                        'SPI/DDIO/external I/O, PLL realization and full firmware service budgets before fit selection']}
    (evidence / 'project-export-v10-results.json').write_text(json.dumps(record, indent=2) + '\n')
    print('V10 prepared: only four explicit diagnostic PAD LOW assignments added to QSF')


if __name__ == '__main__':
    main()
