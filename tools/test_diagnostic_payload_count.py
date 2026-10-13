#!/usr/bin/env python3
"""Original-vs-balanced function oracle and cycle-level actual-BRAM comparison."""
import hashlib
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def run_test(out, name, fixture, sources, marker, negative=False, timeout=240):
    script = out / (name + '.sv')
    script.write_text(fixture)
    command = ['iverilog', '-g2012', '-s', 'tb_companion_payload_buffer', '-o', str(out / (name + '.vvp')), str(script), *map(str, sources)]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    (out / (name + '-compile.log')).write_text(run.stdout + run.stderr)
    assert run.returncode == 0, run.stderr
    run = subprocess.run(['vvp', str(out / (name + '.vvp'))], cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    (out / (name + '-run.log')).write_text(run.stdout + run.stderr)
    assert (run.returncode != 0 if negative else run.returncode == 0) and marker in run.stdout, run.stdout + run.stderr
    return run.stdout

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compact', action='store_true')
    args = parser.parse_args()
    version = 'v6' if args.compact else 'v5'
    evidence = ROOT / 'research/companion/diagnostic-target'
    record = json.loads((evidence / ('project-export-' + version + '-results.json')).read_text())
    base = ROOT / ('build/diagnostic-export-' + version)
    for n, h in record['exportSHA256'].items():
        assert sha(base / n) == h, n
    out = ROOT / ('build/diagnostic-payload-count-compact-test' if args.compact else 'build/diagnostic-payload-count-test')
    out.mkdir(exist_ok=False)
    original = ROOT / 'build/diagnostic-export-v4/project/core/companion_payload_buffer.sv'
    candidate = base / 'project/core/companion_payload_buffer.sv'
    old = out / 'original-at-run.sv'
    old.write_text(original.read_text().replace('module companion_payload_buffer #(', 'module original_payload_buffer #('))
    new = out / 'candidate-at-run.sv'
    new.write_bytes(candidate.read_bytes())
    common = (base / 'project/apf/common.v').read_text()
    start = common.index('module bram_block_dp #(')
    end = common.index('endmodule', start) + len('endmodule')
    ram = out / 'actual-bram.v'
    ram.write_text(common[start:end] + '\n')
    text = (ROOT / 'tests/tb_companion_payload_buffer.sv').read_text()
    instance_start = text.index(' companion_payload_buffer #(')
    instance_end = text.index(');', instance_start) + 2
    inst = text[instance_start:instance_end].replace('companion_payload_buffer #(', 'original_payload_buffer #(').replace(') dut(', ') reference(')
    for name in ['ready', 'owned', 'complete', 'rejected', 'received', 'result', 'cpu_data']:
        inst = inst.replace('(' + name + ')', '(ref_' + name + ')')
    declaration = '''
 wire ref_ready,ref_owned,ref_complete,ref_rejected;
 wire [8:0] ref_received;wire [2:0] ref_result;wire [31:0] ref_cpu_data;
'''
    checker = '''
 always @(negedge clk)begin #1;
  if(reset_n && {ready,owned,complete,rejected,received,result,cpu_data} !==
                {ref_ready,ref_owned,ref_complete,ref_rejected,ref_received,ref_result,ref_cpu_data})
   $fatal(1,"cycle-equivalence payload result/ownership/RAM");
 end
'''
    body = text[:instance_start] + declaration + text[instance_start:instance_end] + '\n' + inst + checker + text[instance_end:]
    extra = '''
 // Reverse writes and missing middle/final words, every admitted byte length.
 for(count=1;count<=256;count=count+1)begin
  begin_read(count);
  for(j=((count-1)/4)*4;j>=0;j=j-4)begin write_word(j);write_word(j);end
  finish_read(count,0);drain_read();
  begin_read(count);
  for(j=0;j<((count-1)/4)*4;j=j+4)write_word(j);
  finish_read(count-((count-1)%4+1),0);drain_read();
  begin_read(count);
  for(j=0;j<count;j=j+4)if(j!=(((count-1)/4)/2)*4)write_word(j);
  finish_read(count-((count-((((count-1)/4)/2)*4)>=4)?4:count-((((count-1)/4)/2)*4)),0);drain_read();
 end
'''
    anchor = ' begin_read(8);write_word(0);write_word(0);'
    assert body.count(anchor) == 1
    body = body.replace(anchor, extra + anchor)
    body = body.replace('PASS payload:', 'PASS balanced payload cycle-equivalence: 1027 commands;')
    body = body.replace('#10000000', '#20000000')
    result = run_test(out, 'controller', body, [old, new, ram], 'PASS balanced payload cycle-equivalence', timeout=60)
    # Function test bypasses controller admission so all512 representable byte
    # counts are covered, including the non-admitted257..511 range.
    header = body[:body.index(' function automatic [7:0] byte_value')]
    oracle = '''
 integer amount,i,j,cases=0;reg [63:0] bitmap,random_bits=64'h6a09e667f3bcc909;
 task check(input [63:0] bits,input [8:0] length);
 begin
  if(dut.delivered(bits,length)!==reference.delivered(bits,length))
   $fatal(1,"count-oracle bits=%h length=%0d expected=%0d actual=%0d",bits,length,reference.delivered(bits,length),dut.delivered(bits,length));
  cases=cases+1;
 end endtask
 initial begin
  for(amount=0;amount<512;amount=amount+1)begin
   check(0,amount);check(~64'b0,amount);check(64'haaaaaaaaaaaaaaaa,amount);check(64'h5555555555555555,amount);
   for(i=0;i<64;i=i+1)begin check(64'b1<<i,amount);check(~(64'b1<<i),amount);end
   for(i=0;i<=64;i=i+1)begin
    bitmap=i==64?~64'b0:((64'b1<<i)-1);check(bitmap,amount);check(~bitmap,amount);
   end
  end
  for(i=0;i<64;i=i+1)for(j=i+1;j<64;j=j+1)
   for(amount=0;amount<=256;amount=amount+1)check((64'b1<<i)|(64'b1<<j),amount);
  for(i=0;i<20000;i=i+1)begin
   random_bits=random_bits^(random_bits<<13);random_bits=random_bits^(random_bits>>7);random_bits=random_bits^(random_bits<<17);
   check(random_bits,random_bits[8:0]);
  end
  check(64'bx,9'd256);check(64'bz,9'd7);check(~64'b0,9'bx);
  $display("PASS balanced count oracle cases=%0d",cases);$finish;
 end
 endmodule
'''
    result += run_test(out, 'oracle', header + oracle, [old, new, ram], 'PASS balanced count oracle', timeout=240)
    mutant = out / 'partial-word-negative.sv'
    needle = '(bytes-offset>=9\'d4)?9\'d4:bytes-offset'
    if args.compact:
        needle = 'if(!bytes[8] && bitmap[bytes[7:2]])partial=bytes[1:0];'
        assert new.read_text().count(needle) == 1
        mutant.write_text(new.read_text().replace(needle, "partial=2'b0;"))
    else:
        assert new.read_text().count(needle) == 1
        mutant.write_text(new.read_text().replace(needle, "9'd4"))
    negative = run_test(out, 'negative', header + oracle, [old, mutant, ram], 'count-oracle', negative=True, timeout=30)
    (out / 'tool-at-run.py').write_bytes(Path(__file__).read_bytes())
    value = {'state': 'passed-balanced-count-function-and-actual-RAM-cycle-comparison', 'result': result, 'negativeResult': negative,
             'exportEvidenceSHA256': sha(evidence / ('project-export-' + version + '-results.json')), 'toolSHA256': sha(Path(__file__)),
             'sourceFixtureSHA256': sha(ROOT / 'tests/tb_companion_payload_buffer.sv'),
             'generatedSHA256': {p.name: sha(p) for p in out.iterdir() if p.is_file() and p.suffix != '.vvp'},
             'limits': 'Finite binary function basis/prefix/complement/pair/random and three unknown probes, plus original-vs-candidate controller cycle comparison with actual template BRAM. Ideal clocks, modeled input command lifetime. Not exhaustive four-state, APF/Pico/native/physical timing/device proof.'}
    (evidence / ('payload-count-compact-proof-results.json' if args.compact else 'payload-count-proof-results.json')).write_text(json.dumps(value, indent=2) + '\n')
    print(result)

if __name__ == '__main__':
    main()
