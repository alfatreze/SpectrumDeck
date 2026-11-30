#!/usr/bin/env python3
"""Classify missing-delay ports from uncommented sources; emit a read-only map probe.

No constraints or exceptions are emitted. A zero fan-in count is supplementary
mapped evidence, never a reason to exempt an active interface.
"""
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ['src/fpga/core/core_top.sv', 'src/fpga/core/psram.sv',
           'src/fpga/core/sdram.sv', 'src/fpga/apf/apf_top.v',
           'src/fpga/apf/io_bridge_peripheral.v', 'src/fpga/apf/io_pad_controller.v']


def uncomment(text):
    # Retain line positions and string literals, including comment-like strings.
    pattern = r'"(?:\\.|[^"\\])*"|/\*.*?\*/|//[^\n]*'
    return re.sub(pattern, lambda m: m[0] if m[0].startswith('"') else
                  re.sub(r'[^\n]', ' ', m[0]), text, flags=re.S)


def coverage_ports(text):
    rows = {'input': [], 'output': []}
    for line in text.splitlines():
        fields = [s.strip() for s in line.split(';')]
        if len(fields) >= 3:
            for direction in rows:
                if fields[2].startswith(f'No {direction} delay was set on'):
                    rows[direction].append(fields[1])
    if not rows['input'] or not rows['output']:
        raise ValueError('Missing timing coverage sections')
    for ports in rows.values():
        if len(ports) != len(set(ports)):
            raise ValueError('Duplicate coverage port')
    return rows


def classify(root, coverage):
    clean = {p: uncomment((root / p).read_text()) for p in SOURCES}
    top = clean[SOURCES[0]]
    assignments = {}
    for m in re.finditer(r'\bassign\s+(\w+)\s*=\s*([^;]+);', top):
        assignments.setdefault(m[1], []).append((m[2].strip(), top[:m.start()].count('\n') + 1))
    records = []
    for direction, ports in coverage_ports(coverage.read_text()).items():
        for port in ports:
            group = port.split('[')[0]
            record = {'port': port, 'direction': direction, 'group': group,
                      'classification': 'unresolved', 'evidence': []}
            assigns = assignments.get(group, [])
            if len(assigns) == 1 and re.fullmatch(r"(?:\d+'[bhdo][0-9a-fxz]+|'[bhdo][0-9a-fxz]+|[01]|\{\d+\{\d+'[bhdo][0-9a-fxz]+\}\})", assigns[0][0], re.I):
                rhs, line = assigns[0]
                record.update(classification='source-static-or-undriven',
                              value=rhs, evidence=[f'{SOURCES[0]}:{line}'])
            elif group.startswith('dram_'):
                record.update(classification='active-sdram', evidence=[SOURCES[2]])
                if group == 'dram_cke':
                    if not re.search(r'assign\s+SDRAM_CKE\s*=\s*1\s*;', clean[SOURCES[2]]):
                        raise ValueError('SDRAM CKE is no longer constant')
                    record.update(classification='source-static-via-controller', value='1')
                elif group == 'dram_clk':
                    record['classification'] = 'active-forwarded-sdram-clock'
            elif group.startswith('cram0_'):
                record.update(classification='active-async-psram', evidence=[SOURCES[1]])
                if group in ('cram0_clk', 'cram0_cre'):
                    signal = group.replace('cram0_', 'cram_')
                    values = re.findall(r'\b' + signal + r'\s*<=\s*([^;]+);', clean[SOURCES[1]])
                    declaration = re.search(r'output\s+reg\s+' + signal + r'\s*=\s*0\b', clean[SOURCES[1]])
                    if not declaration or not values or any(v.strip() != '0' for v in values):
                        raise ValueError('PSRAM static output changed: ' + signal)
                    record.update(classification='source-static-via-controller', value='0')
            elif group.startswith('bridge_'):
                record.update(classification='active-apf-protocol', evidence=SOURCES[3:])
            elif group.startswith('scal_'):
                record.update(classification='active-apf-video-audio', evidence=[SOURCES[3]])
            elif group == 'bist':
                if not re.search(r"assign\s+bist\s*=\s*1'bZ\s*;", clean[SOURCES[3]]):
                    raise ValueError('APF BIST tie-off changed')
                record.update(classification='source-static-or-undriven', value="1'bZ", evidence=[SOURCES[3]])
            # aux_sda is declared and passed through APF, but has no core driver.
            # Leave unresolved until mapped drivers and template semantics reviewed.
            records.append(record)
    return records


def probe_tcl(records, output):
    names = sorted({r['port'] for r in records})
    if any(not re.fullmatch(r'\w+(?:\[\d+\])?', n) for n in names):
        raise ValueError('Unexpected port name')
    return '''package require ::quartus::project
package require ::quartus::sta
project_open ap_core
create_timing_netlist -post_map
read_sdc
update_timing_netlist
set requested {NAMES}
set seen {}
set report [open {OUTPUT} w]
puts $report "port\tfanin_count\tfanin_sample"
foreach_in_collection port [get_ports *] {
 set name [get_node_info -name $port]
 if {[lsearch -exact $requested $name] < 0} {continue}
 lappend seen $name
 set target [get_ports $name]
 if {[get_collection_size $target] != 1} {error "Unexpected port collection: $name"}
 set fanins [get_fanins $target]
 set sample {}
 foreach_in_collection node $fanins {
  if {[llength $sample] < 20} {lappend sample [get_node_info -name $node]}
 }
 puts $report "$name\t[get_collection_size $fanins]\t[join $sample ,]"
}
close $report
if {[lsort $requested] ne [lsort $seen]} {error "Missing or duplicated mapped coverage ports"}
delete_timing_netlist
project_close
'''.replace('NAMES', ' '.join(names)).replace('OUTPUT', str(output))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=ROOT)
    p.add_argument('--coverage', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--probe-output', type=Path, default=Path('/tmp/spectrumdeck-io-fanins.tsv'))
    a = p.parse_args()
    records = classify(a.root, a.coverage)
    report = {'state': 'source-classification-only', 'qualification':
              'No exceptions, I/O budgets, physical timing or device acceptance',
              'sourceSHA256': {s: hashlib.sha256((a.root/s).read_bytes()).hexdigest() for s in SOURCES},
              'coverageSHA256': hashlib.sha256(a.coverage.read_bytes()).hexdigest(),
              'counts': dict(Counter(r['classification'] for r in records)),
              'ports': records}
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(report, indent=2) + '\n')
    a.output.with_suffix('.tcl').write_text(probe_tcl(records, a.probe_output))
    print(json.dumps(report['counts']))


if __name__ == '__main__':
    main()
