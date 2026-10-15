#!/usr/bin/env python3
"""Bind all SPI byte/control endpoints and ordinary paths to strict V12 inputs."""
import hashlib
import json
from pathlib import Path
from review_diagnostic_mailbox_proposal import paths

ROOT = Path(__file__).resolve().parents[1]

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    root = ROOT / 'build/diagnostic-map-v12-retrieved'
    raw = root / 'spi-capture-review'
    status = json.loads((raw/'status.json').read_text())
    assert status['state'] == 'completed'
    for name, digest in status['reportSHA256'].items():
        assert sha(root/name) == digest, name
    inputs = json.loads((root/'inputs.json').read_text())
    assert sha(root/'inputs.json') == status['inputManifestSHA256']
    for name, digest in inputs.items():
        assert sha(root/'project'/name) == digest, name
    assert sha(root/'audit_diagnostic_spi_capture.tcl') == status['scriptSHA256'] == sha(ROOT/'tools/audit_diagnostic_spi_capture.tcl')
    assert sha(root/'run_diagnostic_spi_capture_review.py') == status['runnerSHA256'] == sha(ROOT/'tools/run_diagnostic_spi_capture_review.py')
    clocks = (root/'clock-review/register-clock-sources.txt').read_text().splitlines()
    prefix = 'io_bridge_peripheral:ibs|'
    endpoint_clocks = {}
    def clock(name, expected):
        assert any(s == f'REGISTER_CLOCK {{{name}}} {expected}' or s == f'REGISTER_CLOCK {name} {expected}' for s in clocks),name
        endpoint_clocks[name] = expected
    def check_file(name, source, target, source_clock='clk_74a', target_clock='clk_74a'):
        result = {}
        for check in ('setup','hold'):
            ps = paths(raw/f'{name}-{check}.rpt')
            assert len(ps) == 1, (name,check)
            p = ps[0]
            assert p['from'] == source and p['to'] == target
            assert p['launchClock'] == source_clock and p['latchClock'] == target_clock
            assert float(p['relationshipNs']) == (13.468 if check == 'setup' else 0.0)
            result[check] = p
        return result
    bits = []
    for i in range(8):
        names = [prefix+f'{stem}[{i}]' for stem in ('rx_byte','rx_byte_1','rx_byte_2')]
        for j,name in enumerate(names):
            clock(name,'bridge_spiclk' if j == 0 else 'clk_74a')
        bits.append({'bit':i,'asynchronous':check_file(f'bit-{i}-async',names[0],names[1],'bridge_spiclk'),
                     'ordinaryPipeline':check_file(f'bit-{i}-pipeline',names[1],names[2])})
    control = {'done':prefix+'rx_byte_done', 'pulse1':prefix+'rx_byte_done_r_1','pulse2':prefix+'rx_byte_done_r_2',
               **{k:prefix+'synch_3:s03|'+v+'[0]' for k,v in [('first','stage_1'),('second','stage_2'),('output','o'),('history','stage_3')]}}
    for key,name in control.items():
        clock(name,'bridge_spiclk' if key == 'done' else 'clk_74a')
    controls = {}
    for source,target in [('done','first'),('first','second'),('second','output'),('output','history'),('output','pulse1'),('history','pulse1'),('pulse1','pulse2')]:
        key=f'{source}-{target}'
        controls[key]=check_file('control-'+key,control[source],control[target],'bridge_spiclk' if source=='done' else 'clk_74a')
    ordinary = {}
    for group,expected_count in [('parser',71),('consumer-enable',81)]:
        ordinary[group] = {}
        for check in ('setup','hold'):
            ps = paths(raw/f'{group}-{check}.rpt')
            assert len(ps) == expected_count < 200, (group,check,len(ps))
            for p in ps:
                assert p['launchClock'] == p['latchClock'] == 'clk_74a'
                assert p['to'].startswith(prefix)
                if group == 'parser':
                    assert p['from'] in {prefix+f'rx_byte_2[{i}]' for i in range(8)}
                else:
                    assert p['from'] == control['pulse2']
            if group == 'parser':
                assert {p['from'] for p in ps} == {prefix+f'rx_byte_2[{i}]' for i in range(8)}
            ordinary[group][check] = {'minimumReportedSlackNs':min(float(p['slackNs']) for p in ps), 'paths':ps}
    # This strict audit must not import any experimental exceptions.
    constraints=(raw/'constraints.rpt').read_text()
    for command in ('set_false_path','set_max_delay','set_multicycle_path','set_clock_groups'):
        assert not any(s.lstrip().startswith('; '+command+' ') for s in constraints.splitlines()),command
    assert len((raw/'endpoints.txt').read_text().splitlines()) == 31
    # Bind the native source proof to the exact exported APF source bytes.
    native = ROOT/'research/companion/diagnostic-target/spi-control-delay-results.json'
    sourceproof = json.loads(native.read_text())
    for file in ('io_bridge_peripheral.v','common.v'):
        digest=inputs['apf/'+file]
        assert digest == sourceproof['sourceSHA256']['src/fpga/apf/'+file]
    result={'state':'verified-strict-V12-SPI-endpoints-no-exceptions','status':status,'endpointClocks':endpoint_clocks,
            'bits':bits,'control':controls,'ordinaryConsumers':ordinary,'nativeControlDelayProofSHA256':sha(native),
            'archiveSHA256':sha(root/'spi-capture-reports.tar.gz'),'reviewToolSHA256':sha(Path(__file__)),
            'limits':'Default Slow85 unplaced. Same-edge asynchronous setup/hold values are retained diagnostic reports, not protocol closure. Physical data/control delay, pulse width, byte hold, metastability and external host requirements remain unqualified; no SDC change or fit.'}
    (ROOT/'research/companion/diagnostic-target/spi-capture-v12-results.json').write_text(json.dumps(result,indent=2)+'\n')
    print('31 endpoints verified; 8 asynchronous bit pairs retained; ordinary parser and enable paths checked.')

if __name__ == '__main__':
    main()
