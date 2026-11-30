#!/usr/bin/env python3
"""Prove bank-reused ID16 read plus the qualified writeback CPU traces."""
import hashlib, json, os, subprocess
from pathlib import Path

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);a=p.parse_args()
    root=a.root.resolve(); refs=root/'references'
    parent_path=refs/'t80-combined-read-write-results.json'
    parent=json.loads(parent_path.read_text())
    assert parent['state']=='passed-combined-read-write-regressions'
    old=json.loads((refs/'native-joint-r2-preparation.json').read_text())
    # The baseline files are copied into this isolated bundle; the metadata's
    # original candidate path is host-specific and must never be dereferenced.
    base=root/'baseline'
    for name in ['T80.vhd','T80_Reg.vhd','T80_Pack.vhd','T80_ALU.vhd','T80_MCode.vhd','T80pa.vhd']:
        assert sha(base/name)==old['sourceSHA256']['src/fpga/core/T80/'+name], name
    reuse=parent['reuse'];assert reuse['state']=='reviewed-exact-independent-block-proof-reuse'
    assert reuse['readOracle']['proofSHA256']==sha(refs/'t80-late-select-results.json')
    assert reuse['writeOracle']['proofSHA256']==sha(refs/'t80-register-writeback-results.json')
    # The r4 bank-write transform must be exactly the independently proven oracle.
    from prepare_t80_bank_reused_read import reg_transform, REG_ID_ASSIGN, REG_ID_OUTPUT
    from prepare_t80_register_writeback import reg_transform as write_reg_transform
    import re
    actual=reg_transform((base/'T80_Reg.vhd').read_text())
    assert actual.count(REG_ID_ASSIGN)==1 and actual.count(REG_ID_OUTPUT)==1
    # Strip only r6's read-only output additions; the remainder must be the
    # exact independently proven r4 writeback candidate.
    actual=actual.replace(REG_ID_ASSIGN,'').replace(REG_ID_OUTPUT,'')
    actual=re.sub(r'\bT80_Reg\b','T80_Reg_WB',actual)
    oracle=re.sub(r'\bT80_Reg\b','T80_Reg_WB',write_reg_transform((base/'T80_Reg.vhd').read_text()))
    # The removal leaves harmless empty separator lines; compare normalized
    # source while preserving every non-whitespace token and line ordering.
    normalize=lambda text: '\n'.join(line for line in text.splitlines() if line.strip())+'\n'
    assert hashlib.sha256(normalize(actual).encode()).hexdigest()==hashlib.sha256(normalize(oracle).encode()).hexdigest()
    assert hashlib.sha256(oracle.encode()).hexdigest()==reuse['writeOracle']['candidateSHA256']
    work=json.loads((root/'proof-reuse.json').read_text())
    assert work['state']=='reviewed-exact-independent-block-proof-reuse'
    assert work['parentProofSHA256']==sha(parent_path)
    result={'state':'running','reuseSHA256':sha(root/'proof-reuse.json'),'parentProofSHA256':sha(parent_path),
            'baselineSHA256':{n+'.vhd':sha(base/(n+'.vhd')) for n in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']},'cases':{}}
    (root/'proof-results.json').write_text(json.dumps(result,indent=2)+'\n')
    ghdl='/tmp/spectrumdeck-vhdl-tools/runtime/usr/bin/ghdl'
    env=dict(os.environ,LD_LIBRARY_PATH='/tmp/spectrumdeck-vhdl-tools/runtime/usr/lib/x86_64-linux-gnu',GHDL_PREFIX='/tmp/spectrumdeck-vhdl-tools/runtime/usr/lib/ghdl/mcode')
    try:
        profiles=['negative','block','extended','ports','instruction','interrupt']
        for profile in profiles:
            out=root/('cpu-'+profile);log=root/('cpu-'+profile+'.log')
            fixture='instruction' if profile=='negative' else profile
            cmd=['python3',str(root/'tools/test_t80_bank_reused_read_cpu.py'),'--baseline',str(root/'baseline'),'--output',str(out),'--ghdl',ghdl,'--runtime-root','/tmp/spectrumdeck-vhdl-tools/runtime','--fixture',fixture]
            if profile!='block': cmd.append('--skip-bank-oracle')
            if profile=='negative':cmd.append('--negative')
            proc=subprocess.run(cmd,cwd=root,env=env,capture_output=True,text=True,timeout=900)
            log.write_text('$ '+' '.join(cmd)+'\n'+proc.stdout+proc.stderr)
            if not (out/'results.json').exists():
                result.update(state='failed',error='subprocess exited before writing results.json',failedProfile=profile,returnCode=proc.returncode,logSHA256=sha(log))
                (root/'proof-results.json').write_text(json.dumps(result,indent=2)+'\n')
                raise RuntimeError('subprocess exited before writing results.json: '+profile)
            trial=json.loads((out/'results.json').read_text())
            if profile=='negative':
                assert proc.returncode!=0 and trial['state']=='failed' and 'Combined CPU WZ mismatch' in (out/'run.log').read_text(), 'wrong-selector negative did not hit WZ observer'
                result['negative']={'state':'expected-wrong-read-bank-detected','resultsSHA256':sha(out/'results.json'),'runLogSHA256':sha(out/'run.log')}
            else:
                assert proc.returncode==0 and trial['state']=='passed', 'paired CPU failed '+profile
                result['cases'][profile]={k:v for k,v in trial.items() if k!='output'}
            result['inputSHA256']={str(q.relative_to(root)):sha(q) for folder in ['tools','tests','baseline'] for q in (root/folder).rglob('*') if q.is_file() and '__pycache__' not in str(q)}
            (root/'proof-results.json').write_text(json.dumps(result,indent=2)+'\n')
            print(profile+' complete',flush=True)
        result['state']='passed-bank-reused-read-regressions'
    except Exception as exc:
        result.update(state='failed',error=str(exc));raise
    finally:
        result['evidenceSHA256']={str(q.relative_to(root)):sha(q) for q in root.rglob('*') if q.is_file() and q.name!='proof-results.json' and '__pycache__' not in str(q) and q.suffix not in ['.cf']}
        (root/'proof-results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['state'],flush=True)

if __name__=='__main__':main()
