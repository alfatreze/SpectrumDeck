#!/usr/bin/env python3
"""Package an isolated proof input from the hash-verified selected joint-r2."""
import hashlib,json,shutil,tempfile,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    ev=ROOT/'research/companion/diagnostic-target';parent=json.loads((ev/'native-joint-r2-preparation.json').read_text());base=Path(parent['candidate'])
    for n,h in parent['sourceSHA256'].items():assert sha(base/n)==h,n
    proof=json.loads((ev/'t80-combined-read-write-results.json').read_text());assert proof['state']=='passed-combined-read-write-regressions'
    out=Path(tempfile.mkdtemp(prefix='native-cpu-bank-onehot-r7-proof-input-',dir=ROOT/'build'))
    bd=out/'baseline';bd.mkdir()
    for n in ['T80_Pack.vhd','T80_ALU.vhd','T80_MCode.vhd','T80_Reg.vhd','T80.vhd','T80pa.vhd']:
        shutil.copy2(base/'src/fpga/core/T80'/n,bd/n)
    (out/'tests').mkdir();(out/'tools').mkdir()
    for n in ['tb_t80_port_reads.vhd','tb_t80_instruction_paths.vhd','tb_t80_interrupt_mux.vhd']:
        shutil.copy2(ROOT/'tests'/n,out/'tests'/n)
    for n in ['prepare_t80_bank_reused_onehot.py','prepare_t80_register_writeback.py','prepare_t80_control_cone.py','prepare_t80_operand_routing.py','prepare_t80_block_io.py','test_t80_bank_reused_read_cpu.py','test_t80_bank_reused_onehot_cpu.py','run_t80_bank_reused_onehot_proof.py']:
        shutil.copy2(ROOT/'tools'/n,out/'tools'/n)
    source_hash={str(q.relative_to(out)):sha(q) for q in out.rglob('*') if q.is_file()}
    archive=out.with_suffix('.tar.gz')
    with tarfile.open(archive,'w:gz') as t:
        for q in out.rglob('*'):
            if q.is_file():t.add(q,arcname=str(q.relative_to(out)))
    result={'state':'prepared-proof-only-input','root':str(out),'archive':str(archive),'archiveSHA256':sha(archive),'baselinePreparationSHA256':sha(ev/'native-joint-r2-preparation.json'),'baselineInputSHA256':parent['sourceSHA256'],'priorCPUProofSHA256':sha(ev/'t80-combined-read-write-results.json'),'inputFiles':len(source_hash),'inputSHA256':source_hash,'limits':'Proof fixtures and selected baseline source only; no map, fit, assembly or deployment.'}
    (ev/'native-cpu-bank-onehot-r7-proof-input.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k] for k in ['root','archive','archiveSHA256','inputFiles']},indent=2))
if __name__=='__main__':main()
