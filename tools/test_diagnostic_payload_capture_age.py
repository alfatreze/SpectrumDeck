#!/usr/bin/env python3
"""Observe actual length/write enables and result captures, never value-change age."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    base = ROOT / 'build/diagnostic-export-v6/project/core/companion_payload_buffer.sv'
    record = json.loads((ROOT / 'research/companion/diagnostic-target/project-export-v6-results.json').read_text())
    assert sha(base) == record['exportSHA256']['project/core/companion_payload_buffer.sv']
    proof = json.loads((ROOT / 'research/companion/diagnostic-target/payload-count-compact-proof-results.json').read_text())
    raw = ROOT / 'build/diagnostic-payload-count-compact-test'
    for n in ['controller.sv', 'original-at-run.sv', 'actual-bram.v']:
        assert sha(raw / n) == proof['generatedSHA256'][n]
    out = ROOT / 'build/diagnostic-payload-capture-age-test'
    out.mkdir(exist_ok=False)
    for n in ['original-at-run.sv', 'actual-bram.v']:
        (out / n).write_bytes((raw / n).read_bytes())
    text = (raw / 'controller.sv').read_text()
    # Reach the earliest result with done already high at admission. A write
    # one edge later is included by the original settling edge, not delayed.
    anchor = ' for(count=1;count<=256;count=count+1)begin'
    earliest = '''
 for(count=1;count<=256;count=count+1)begin
  @(negedge clk);n=count;start=1;done=1;err=0;drained=0;release_req=0;
  @(negedge clk);start=0;wr=1;addr=32'h60000000;data=32'h135ca5ee;
  @(negedge clk);wr=0;done=0;
  @(negedge clk);
  if(!complete || received!=(count<4?count:4))$fatal(1,"earliest completion/count");
  drain_read();
 end
'''
    assert text.count(anchor) == 2
    text = text.replace(anchor, earliest + anchor, 1)
    text = text.replace('PASS balanced payload cycle-equivalence: 1027 commands;', 'PASS capture-age actual controller: 1283 commands;')
    # Checks use pre-NBA values just as the actual result RHS does. The
    # instrumentation stamps every actual length assignment, even if equal.
    observation = '''
 integer diag_edge=0,diag_length_edge=-100000,diag_bitmap_edge=-100000;
 integer diag_results=0,diag_min_length=100000,diag_min_bitmap=100000,diag_min_write_length=100000;
 always @(posedge clk_74a)begin
  diag_edge<=diag_edge+1;
  if(reset_n && settling)begin
   if(diag_edge-diag_length_edge<2)$fatal(1,"length capture age below two");
   if(diag_edge-diag_length_edge<diag_min_length)diag_min_length=diag_edge-diag_length_edge;
   if(diag_bitmap_edge>=0 && diag_edge-diag_bitmap_edge<diag_min_bitmap)diag_min_bitmap=diag_edge-diag_bitmap_edge;
   if(diag_bitmap_edge>=0 && diag_edge-diag_bitmap_edge<1)$fatal(1,"bitmap capture age below one");
   diag_results=diag_results+1;
  end
  if(reset_n && capture && diag_edge-diag_length_edge<diag_min_write_length)diag_min_write_length=diag_edge-diag_length_edge;
 end
 final begin
  $display("AGE results=%0d length_min=%0d bitmap_min=%0d length_to_write_min=%0d",diag_results,diag_min_length,diag_min_bitmap,diag_min_write_length);
 end
'''
    def instrument(source):
        assert source.count('    assign ready') == 1
        source = source.replace('    assign ready', observation + '    assign ready', 1)
        source = source.replace('length<=requested_bytes;', 'length<=requested_bytes;diag_length_edge<=diag_edge;')
        source = source.replace('if(capture)written[relative[7:2]]<=1;', 'if(capture)begin written[relative[7:2]]<=1;diag_bitmap_edge<=diag_edge;end')
        assert 'diag_length_edge<=diag_edge;' in source
        return source
    mutated = base.read_text().replace('settling<=1;pending_error<=transfer_error;', 'length<=requested_bytes;settling<=1;pending_error<=transfer_error;')
    results = []
    fixture = out / 'fixture-at-run.sv'
    fixture.write_text(text)
    for name, source in [('positive', base.read_text()), ('negative', mutated)]:
        rtl = out / (name + '-instrumented.sv')
        rtl.write_text(instrument(source))
        run = subprocess.run(['iverilog', '-g2012', '-s', 'tb_companion_payload_buffer', '-o', str(out / (name + '.vvp')), str(fixture), str(rtl), str(out / 'original-at-run.sv'), str(out / 'actual-bram.v')], cwd=ROOT, capture_output=True, text=True)
        (out / (name + '-compile.log')).write_text(run.stdout + run.stderr)
        assert run.returncode == 0, run.stderr
        run = subprocess.run(['vvp', str(out / (name + '.vvp'))], cwd=ROOT, capture_output=True, text=True, timeout=60)
        (out / (name + '-run.log')).write_text(run.stdout + run.stderr)
        if name == 'positive':
            assert run.returncode == 0 and 'PASS capture-age actual controller' in run.stdout, run.stdout
            assert 'length_min=2 bitmap_min=1 length_to_write_min=1' in run.stdout, run.stdout
        else:
            assert run.returncode != 0 and 'length capture age below two' in run.stdout, run.stdout
        results.append(run.stdout)
    (out / 'tool-at-run.py').write_bytes(Path(__file__).read_bytes())
    value = {'state': 'passed-actual-controller-capture-age-and-negative-probe', 'result': results[0], 'negativeResult': results[1],
             'sourceSHA256': {'candidate': sha(base), 'tool': sha(Path(__file__))},
             'generatedSHA256': {p.name: sha(p) for p in out.iterdir() if p.is_file() and p.suffix != '.vvp'},
             'contract': 'Only reset/accepted start writes length. Result updates only on settling, which can first become active one owned edge after start; first result capture is >=2 parent edges after accepted length. Actual bitmap can update >=1 edge before result, and length can affect RAM write at age1; no blanket length-to-buffer or bitmap2cycle scope.',
             'limits': 'Finite actual-controller ideal-clock binary traces plus RTL predicate argument, not formal exhaustive state or physical proof. Joint lifetime reset required; reset recovery/removal excluded from data-age assertion. Diagnostic proposal only; no exceptions adopted.'}
    (ROOT / 'research/companion/diagnostic-target/payload-capture-age-results.json').write_text(json.dumps(value, indent=2) + '\n')
    print('\n'.join(results))

if __name__ == '__main__':
    main()
