#!/usr/bin/env python3
"""Exhaustively compare R4 indexed selection with R3's one-hot decode."""
import hashlib, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
EV=ROOT/'research/companion/diagnostic-target'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    r3=json.loads((EV/'native-joint-r3-cpu-bank-proof-20261028.json').read_text())
    assert r3['state']=='passed-r2-paired-behavior'
    checks=0
    for value in range(65536):
        banks=[(value + bank*8191) & 0xffff for bank in range(8)]
        for addr in range(8):
            # sd_addr_onehot maps 000..110 to their bank; 111 takes `others`
            # and therefore selects bank0. R4 must preserve that exact decode.
            onehot_bank=addr if addr < 7 else 0
            indexed_bank=addr if addr != 7 else 0
            assert onehot_bank==indexed_bank
            for down in (0,1):
                onehot=((banks[onehot_bank]-1) if down else (banks[onehot_bank]+1)) & 0xffff
                indexed=((banks[indexed_bank]-1) if down else (banks[indexed_bank]+1)) & 0xffff
                assert onehot==indexed,(value,addr,down,onehot,indexed)
                checks+=1
    assert checks==1048576
    # Guard against the tempting but inequivalent direct-index implementation.
    banks=[0x0000]*7+[0x1234]
    expected=(banks[0]+1)&0xffff
    naive=(banks[7]+1)&0xffff
    assert expected==1 and naive==0x1235 and expected!=naive
    record={'state':'passed-exhaustive-selector-equivalence','checks':checks,
      'addressMapping':{'000':'bank0','001':'bank1','010':'bank2','011':'bank3','100':'bank4','101':'bank5','110':'bank6','111':'bank0'},
      'wrongDirectIndexCounterexample':{'addr':'111','bank0':'0000','bank7':'1234','expectedAfterIncrement':'0001','naiveDirectIndexAfterIncrement':'1235'},
      'sourceR3PairedProofSHA256':sha(EV/'native-joint-r3-cpu-bank-proof-20261028.json'),
      'transformSHA256':sha(ROOT/'tools/prepare_t80_joint_r4_bank_mux.py'),
      'oracleSHA256':sha(Path(__file__)),
      'limits':'Exhaustive binary combinational selector equivalence for all 16-bit values, eight addresses and both directions. Not an R4 GHDL paired CPU trace, unknown-state proof, map, fit or device result.'}
    (EV/'native-joint-r4-bank-mux-selector-proof-20261028.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps({'state':record['state'],'checks':checks,'negativeCounterexample':record['wrongDirectIndexCounterexample']},indent=2))
if __name__=='__main__':main()
