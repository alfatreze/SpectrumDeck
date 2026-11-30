#!/usr/bin/env python3
"""Extract documented inactive physical defaults without changing production top."""
import argparse,hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def derive(text,license_header):
 start=text.index('module core_top (');end=text.index('// logical connections')
 ports=text[start:end].replace('module core_top (','module companion_diagnostic_safe_pins (',1)
 # Discard the trailing logical-section separators and final port comma.
 at=ports.index('output  wire            vpll_feed,')+len('output  wire            vpll_feed')
 ports=ports[:at]+'\n);\n'
 begin=text.index('// not using the IR port');finish=text.index('// for bridge write data',begin)
 defaults=text[begin:finish]
 defaults=defaults.replace('assign bridge_endian_little = 0;','')
 anchor="assign dram_dqm = 'h0;"
 if defaults.count(anchor)!=1:raise ValueError('DRAM default anchor drift')
 defaults=defaults.replace(anchor,"assign dram_dqm = 2'b11; // both byte lanes masked while CKE=0")
 defaults+='assign aux_sda = 1\'bz; // unused RFU bidirectional pin\n'
 names=re.findall(r'assign\s+(\w+)\s*=',defaults)
 if len(names)!=len(set(names)):raise ValueError('Duplicate static pin driver')
 return license_header+'\n// Diagnostic static pin excerpt from Analogue core-template.\n// DQM masks both lanes; aux_sda explicitly released. No active bus controller.\n'+ports+defaults+'endmodule\n'
def main():
 p=argparse.ArgumentParser();p.add_argument('--template',type=Path,default=Path('/tmp/spectrumdeck-analogue-pocket-dev-skill/references/repo-src/core_top.template.v'));args=p.parse_args()
 target=ROOT/'src/fpga/diagnostic/companion_diagnostic_safe_pins.sv'
 if target.exists():raise ValueError('Preserve existing extraction')
 licensed=ROOT/'src/fpga/apf/io_pad_controller.v';text=licensed.read_text();header=text[:text.index('// pad controller')]
 result=derive(args.template.read_text(),header);target.write_text(result)
 record={'state':'static-defaults-extracted-not-physical','templateSHA256':sha(args.template),'template':str(args.template),'licenseSourceSHA256':sha(licensed),'sourceSHA256':sha(target),'toolSHA256':sha(Path(__file__)),'changes':['Removed logical ports and bridge-endian assignment','Unused SDRAM DQM11 instead of template00 while CKE0/commands111','Explicitly release unused aux_sda'],'qualification':'Template physical default extraction, not Quartus output-enable/pin assignments/safe fulltop/electrical/Pocket qualification.'}
 (ROOT/'research/companion/diagnostic-target/safe-pins-preparation.json').write_text(json.dumps(record,indent=2)+'\n');print('Extracted inactive template physical pins; no production top change')
if __name__=='__main__':main()
