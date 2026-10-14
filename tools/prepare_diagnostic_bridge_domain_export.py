#!/usr/bin/env python3
"""Keep the already-bridged APF command interface in clk_74a; preserve V8."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 evidence=ROOT/'research/companion/diagnostic-target';parent=evidence/'project-export-v8-results.json';prior=json.loads(parent.read_text());base=ROOT/'build/diagnostic-export-v8'
 for n,h in prior['exportSHA256'].items():assert sha(base/n)==h,n
 relative='project/diagnostic/companion_diagnostic_core_body.svh';old=(base/relative).read_text()
 anchor=" .i_clk_sync(pico),.supervisor_reset_n(sr),.i_write_strobe(bridge_strobe),.i_request_flag(1'b0),"
 replacement=""" // Tagged command_link has already crossed packet/strobe into clk_74a.
 // The APF adapter must capture them in that same domain, not recross raw
 // bridge outputs through a supervisor-clocked internal command mailbox.
 .i_clk_sync(clk_74a),.supervisor_reset_n(br),.i_write_strobe(bridge_strobe),.i_request_flag(1'b0),"""
 assert old.count(anchor)==1
 source=ROOT/'src/fpga/diagnostic/companion_diagnostic_core_body.svh';assert source.read_text()==old.replace(anchor,replacement)
 out=ROOT/'build/diagnostic-export-v9';assert not out.exists();shutil.copytree(base,out);shutil.copyfile(source,out/relative)
 hashes={str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file()};changed=[n for n,h in hashes.items() if prior['exportSHA256'].get(n)!=h];assert changed==[relative]
 record={**prior,'state':'APF-interface-bridge-domain-candidate-not-mapped-not-deployable','parentEvidenceSHA256':sha(parent),'exportSHA256':hashes,'changedFiles':changed,
 'bridgeDomainChange':{'path':relative,'sourceSHA256':{str(f.relative_to(ROOT)):sha(f) for f in [source,Path(__file__)]},'change':'APF internal mailbox source clk/reset now clk_74a/br, matching already-bridged tagged packet/strobe. No production APF source or command FSM edit.',
 'reason':'V8 command_link destination was bridge domain but APF transfer.command_box source was supervisor domain; raw recapture was unsynchronized despite modeled command goldens.'},
 'gates':['Native full command/cancel/reload/raster replay','Mapped APF command_box source clock becomes clk_74a; no raw bridge-to-supervisor capture','SPI/reset/RAMclock/DDIO/IO/physical budgets before fit']}
 (evidence/'project-export-v9-results.json').write_text(json.dumps(record,indent=2)+'\n');print('V9 frozen: only diagnostic APF source clock/reset binding changed')
if __name__=='__main__':main()
