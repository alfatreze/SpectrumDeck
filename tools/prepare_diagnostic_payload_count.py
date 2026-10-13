#!/usr/bin/env python3
"""Create a count-only diagnostic candidate from the preserved V4 export."""
import hashlib
import argparse
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compact', action='store_true')
    args = parser.parse_args()
    path = ROOT / 'research/companion/diagnostic-target/project-export-v4-results.json'
    record = json.loads(path.read_text())
    base = ROOT / 'build/diagnostic-export-v4'
    for n, h in record['exportSHA256'].items():
        assert sha(base / n) == h, n
    version = 'v6' if args.compact else 'v5'
    out = ROOT / ('build/diagnostic-export-' + version)
    assert not out.exists(), 'Preserve prior candidate'
    shutil.copytree(base, out)
    relative = 'project/core/companion_payload_buffer.sv'
    source = out / relative
    old = source.read_text()
    start = old.index('    function automatic [8:0] delivered(')
    end = old.index('    endfunction', start) + len('    endfunction')
    replacement = '''    function automatic [8:0] delivered(input [63:0] bitmap,input [8:0] bytes);
        integer i;
        reg [8:0] offset;
        reg [8:0] tree [1:127];
        begin
            // Exactly the original per-word byte contribution, including the
            // partial final word. All offsets are representable in nine bits.
            for(i=0;i<64;i=i+1)begin
                offset=i*4;
                tree[64+i]=9'd0;
                if(bitmap[i] && offset<bytes)
                    tree[64+i]=(bytes-offset>=9'd4)?9'd4:bytes-offset;
            end
            // Six balanced addition levels; no state, pipeline or new capture.
            for(i=63;i>=1;i=i-1)tree[i]=tree[2*i]+tree[2*i+1];
            delivered=tree[1];
        end
    endfunction'''
    if args.compact:
        replacement = '''    function automatic [8:0] delivered(input [63:0] bitmap,input [8:0] bytes);
        integer i;
        reg [6:0] words,index;
        reg [63:0] full;
        reg [1:0] pairs [0:31];
        reg [2:0] fours [0:15];
        reg [3:0] eights [0:7];
        reg [4:0] sixteens [0:3];
        reg [5:0] thirtytwos [0:1];
        reg [6:0] count;
        reg [1:0] partial;
        begin
            words=bytes[8:2];
            // Full words carry weight four. Count only words inside bytes.
            for(i=0;i<64;i=i+1)begin
                index=i;
                full[i]=1'b0;
                if(bitmap[i] && index<words)full[i]=1'b1;
            end
            for(i=0;i<32;i=i+1)pairs[i]={1'b0,full[2*i]}+{1'b0,full[2*i+1]};
            for(i=0;i<16;i=i+1)fours[i]={1'b0,pairs[2*i]}+{1'b0,pairs[2*i+1]};
            for(i=0;i<8;i=i+1)eights[i]={1'b0,fours[2*i]}+{1'b0,fours[2*i+1]};
            for(i=0;i<4;i=i+1)sixteens[i]={1'b0,eights[2*i]}+{1'b0,eights[2*i+1]};
            for(i=0;i<2;i=i+1)thirtytwos[i]={1'b0,sixteens[2*i]}+{1'b0,sixteens[2*i+1]};
            count={1'b0,thirtytwos[0]}+{1'b0,thirtytwos[1]};
            // At most one partial word. Counts >=256 exhaust the buffer.
            partial=2'b0;
            if(!bytes[8] && bitmap[bytes[7:2]])partial=bytes[1:0];
            // No final carry chain: full-word bytes have two zero low bits.
            delivered={count,partial};
        end
    endfunction'''
    new = old[:start] + replacement + old[end:]
    assert new[:start] == old[:start] and new[start+len(replacement):] == old[end:]
    source.write_text(new)
    hashes = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
    changes = [n for n, h in hashes.items() if record['exportSHA256'][n] != h]
    assert changes == [relative], changes
    result = {**record, 'state': 'prepared-balanced-payload-count-diagnostic-export',
              'baseExportEvidenceSHA256': sha(path), 'toolSHA256': sha(Path(__file__)),
              'exportSHA256': hashes, 'changedFiles': changes,
              'payloadCountChange': {'path': relative, 'originalSHA256': record['exportSHA256'][relative], 'candidateSHA256': sha(source),
                                     'originalFunction': old[start:end], 'candidateFunction': replacement,
                                     'scope': 'Only combinational delivered function changes. Original FPGA sources and V4 export preserved.'},
              'gates': ['Function/controller/native proofs pending', 'Map comparison pending', 'No fit or assembly/card copy']}
    result['countVariant'] = 'width-bounded-full-word-popcount-and-partial' if args.compact else 'balanced-nine-bit-weight-tree'
    dest = ROOT / ('research/companion/diagnostic-target/project-export-' + version + '-results.json')
    assert not dest.exists(), 'Preserve prior evidence'
    dest.write_text(json.dumps(result, indent=2) + '\n')
    print('Prepared ' + version + ': only exported payload delivered function changed; no capture-cycle change')

if __name__ == '__main__':
    main()
