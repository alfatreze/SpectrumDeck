#!/usr/bin/env python3
"""Opt-in full APF wrapper derivative; original PHY/DDIO/pin wiring preserved."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def derive(source):
 anchor='module apf_top ('
 replacement='''module companion_diagnostic_apf_top #(
 parameter SLOT_CONFIGURED=0,
 parameter [15:0] CATALOG_SLOT=0,
 parameter [23:0] TRANSPORT_WINDOW=0,CATALOG_WINDOW=0,METADATA_WINDOW=0,
 parameter [31:0] BUFFER_BASE=0,
 parameter ROM_FILE="",FONT_FILE=""
)('''
 core='core_top ic ('
 core_replacement='''companion_diagnostic_core_top #(.SLOT_CONFIGURED(SLOT_CONFIGURED),.CATALOG_SLOT(CATALOG_SLOT),
 .TRANSPORT_WINDOW(TRANSPORT_WINDOW),.CATALOG_WINDOW(CATALOG_WINDOW),.METADATA_WINDOW(METADATA_WINDOW),
 .BUFFER_BASE(BUFFER_BASE),.ROM_FILE(ROM_FILE),.FONT_FILE(FONT_FILE)) ic ('''
 assert source.count(anchor)==1 and source.count(core)==1
 result=source.replace(anchor,replacement).replace(core,core_replacement)
 assert result.replace(replacement,anchor).replace(core_replacement,core)==source
 return result
if __name__=='__main__':
 source=ROOT/'src/fpga/apf/apf_top.v';dest=ROOT/'src/fpga/diagnostic/companion_diagnostic_apf_top.v'
 if dest.exists():raise ValueError('Preserve existing APF wrapper revision')
 dest.write_text(derive(source.read_text()))
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 record={'state':'prepared-default-disabled','sourceSHA256':sha(source),'generatedSHA256':sha(dest),'toolSHA256':sha(Path(__file__)),'delta':'Rename top, add explicit disabled-by-default parameters, bind isolated core with parameter forwarding. Exact inverse equality verifies all inherited PHY/DDIO/pin assignments unchanged.','limits':'No configured entrypoint/JSON/initializers/constraints/QSF/map/fit/device qualification.'}
 (ROOT/'research/companion/diagnostic-target/apf-top-preparation.json').write_text(json.dumps(record,indent=2)+'\n');print('Prepared isolated APF physical wrapper; inherited original unchanged')
