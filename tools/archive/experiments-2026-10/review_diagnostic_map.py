#!/usr/bin/env python3
"""Summarize retrieved standalone map reports only after hash verification."""
import argparse
import hashlib
import json
from pathlib import Path
import re

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--retrieved-root', required=True, type=Path)
    parser.add_argument('--evidence', required=True, type=Path)
    args = parser.parse_args()
    root = args.retrieved_root.resolve()
    status = json.loads((root / 'analysis/status.json').read_text())
    review = None
    if status['state'] != 'completed':
        review = json.loads((root / 'analysis-input-review.json').read_text())
        assert review['state'] == 'completed-after-exact-version-metadata-review'
        assert review['originalFlowStatusSHA256'] == sha(root / 'analysis/status.json')
    for n, h in status['reportSHA256'].items():
        assert sha(root / n) == h, 'Report drift: ' + n
    inputs = json.loads((root / 'inputs.json').read_text())
    assert sha(root / 'inputs.json') == status['inputManifestSHA256']
    for n, h in inputs.items():
        accepted = review['acceptedInputSHA256'][n] if review else h
        assert sha(root / 'project' / n) == accepted, 'Frozen input drift: ' + n
    summary = (root / 'project/output_files/diagnostic.map.summary').read_text()
    resources = {}
    for label in ['Total registers', 'Total block memory bits', 'Total DSP Blocks', 'Total PLLs']:
        match = re.search(re.escape(label) + r'\s*:\s*([\d,]+)', summary)
        assert match, 'Missing resource field ' + label
        resources[label] = int(match[1].replace(',', ''))
    report = (root / 'project/output_files/diagnostic.map.rpt').read_text()
    memory = []
    for line in report.splitlines():
        fields = [x.strip() for x in line.split(';')[1:-1]]
        if len(fields) == 9 and fields[2] in ['ROM', 'Simple Dual Port', 'Single Port', 'True Dual Port'] and fields[3].isdigit():
            memory.append(dict(zip(['name', 'type', 'mode', 'depthA', 'widthA', 'depthB', 'widthB', 'bits', 'initializer'], fields)))
    assert memory, 'No RAM Summary rows recognized; inspect actual report format'
    coverage = {}
    for line in (root / 'analysis/coverage.rpt').read_text().splitlines():
        fields = [x.strip() for x in line.split(';')[1:-1]]
        if len(fields) == 2 and fields[1].isdigit():
            coverage[fields[0]] = int(fields[1])
    paths = {}
    for check in ['setup', 'hold', 'recovery', 'removal']:
        text = (root / 'analysis' / (check + '.rpt')).read_text()
        matches = re.findall(r'Slack\s*;\s*([+-]?\d+\.\d+)', text)
        paths[check] = {'reportedSlackNs': [float(v) for v in matches], 'reportSHA256': sha(root / 'analysis' / (check + '.rpt'))}
    clock_rows = []
    for line in (root / 'analysis/clocks.rpt').read_text().splitlines():
        fields = [x.strip() for x in line.split(';')[1:-1]]
        if len(fields) >= 17 and fields[1] in ['Base', 'Generated']:
            clock_rows.append(fields)
    assert clock_rows, 'No clock rows recognized; inspect actual report format'
    result = {'state': 'hash-verified-mapped-diagnostic-summary', 'flow': status,
              'metadataReview': review,
              'inputCount': len(inputs), 'resources': resources, 'memoryRows': memory,
              'coverage': coverage, 'clockRows': clock_rows, 'unplacedPaths': paths,
              'reviewToolSHA256': sha(Path(__file__)),
              'limits': 'Summary and unplaced estimates only. Memory packing, register/RAM clock ownership, effective constraints, CDC/reset/I/O/forwarded DDIO and every physical corner remain separate gates. No fit/assembly/device acceptance.'}
    args.evidence.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'resources': resources, 'memoryRowCount': len(memory), 'coverage': coverage}, indent=2))

if __name__ == '__main__':
    main()
