#!/usr/bin/env python3
"""Create a count-only diagnostic candidate from the preserved V4 export."""
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    path = ROOT / 'research/companion/diagnostic-target/project-export-v4-results.json'
    record = json.loads(path.read_text())
    base = ROOT / 'build/diagnostic-export-v4'
    for n, h in record['exportSHA256'].items():
        assert sha(base / n) == h, n
    out = ROOT / 'build/diagnostic-export-v5'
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
    dest = ROOT / 'research/companion/diagnostic-target/project-export-v5-results.json'
    assert not dest.exists(), 'Preserve prior evidence'
    dest.write_text(json.dumps(result, indent=2) + '\n')
    print('Prepared V5: only exported payload delivered function changed; no capture-cycle change')

if __name__ == '__main__':
    main()
