#!/usr/bin/env python3
"""Isolated source-explicit DDIO QIP; never invent missing inherited metadata."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 source=ROOT/'src/fpga/apf/mf_ddio_bidir_12.qip';text=source.read_text()
 omitted='set_global_assignment -name MISC_FILE [file join $::quartus(qip_path) "mf_ddio_bidir_12.ppf"]\n'
 assert text.count(omitted)==1
 out=ROOT/'src/fpga/diagnostic/ip/ddio';out.mkdir(parents=True,exist_ok=True)
 qip=out/'mf_ddio_bidir_12.qip';rtl=out/'mf_ddio_bidir_12.v';original=ROOT/'src/fpga/apf/mf_ddio_bidir_12.v'
 assert not qip.exists() and not rtl.exists(),'Preserve existing diagnostic IP revision'
 qip.write_text(text.replace(omitted,''));shutil.copyfile(original,rtl)
 assert qip.read_text()+omitted==text and sha(original)==sha(rtl)
 record={'state':'isolated-source-reference-resolved-not-mapped','sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in [source,original]},'generatedSHA256':{str(p.relative_to(ROOT)):sha(p) for p in [qip,rtl]},'toolSHA256':sha(Path(__file__)),'delta':'Only omitted exact MISC_FILE reference to absent PPF, normalized LF text. All IP metadata and VERILOG_FILE assignments retained; vendor RTL byte-identical. Original inherited QIP and prior unresolved manifest preserved.','limits':'No PPF content invented, no claim about Quartus treatment of missing MISC_FILE or physical pin/DDIO implementation; explicit source-only diagnostic QIP still requires actual tool/map/physical review.'}
 (ROOT/'research/companion/diagnostic-target/ddio-source-review.json').write_text(json.dumps(record,indent=2)+'\n');print('Prepared isolated DDIO source QIP; original RTL/QIP preserved')
if __name__=='__main__':main()
