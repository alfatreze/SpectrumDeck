#!/usr/bin/env python3
"""Generate isolated APF-compatible diagnostic core; no production replacement."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TEMPLATE=Path('/tmp/spectrumdeck-analogue-pocket-dev-skill/references/repo-src/core_top.template.v')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 text=TEMPLATE.read_text();start=text.index('module core_top (');end=text.index(');',start)+2
 header=text[start:end].replace('module core_top (','''module companion_diagnostic_core_top #(
 parameter SLOT_CONFIGURED=0,
 parameter [15:0] CATALOG_SLOT=0,
 parameter [23:0] TRANSPORT_WINDOW=0,CATALOG_WINDOW=0,METADATA_WINDOW=0,
 parameter [31:0] BUFFER_BASE=0,
 parameter ROM_FILE="",FONT_FILE=""
)(''').replace('output  reg     [31:0]  bridge_rd_data','output  wire    [31:0]  bridge_rd_data')
 pins=ROOT/'src/fpga/diagnostic/companion_diagnostic_safe_pins.sv';safe=pins.read_text()
 declarations=safe[safe.index('module companion_diagnostic_safe_pins ('):safe.index(');')]
 ports=re.findall(r'^(?:input|output|inout)\s+wire\s*(?:\[[^\]]+\])?\s*(\w+)',declarations,re.M)
 inherited=safe[:safe.index('// Diagnostic static pin excerpt')]
 generated=inherited+'\n`default_nettype none\n'+header+'\n companion_diagnostic_safe_pins inactive(\n'+',\n'.join(f' .{n}({n})' for n in ports)+');\n `include "companion_diagnostic_core_body.svh"\nendmodule\n`default_nettype wire\n'
 dest=ROOT/'src/fpga/diagnostic/companion_diagnostic_core_top.sv'
 if dest.exists():raise ValueError('Preserve existing physical core revision')
 dest.write_text(generated)
 record={'state':'core-boundary-generated-not-physical-qualified','sourceSHA256':{str(TEMPLATE):sha(TEMPLATE),str(pins.relative_to(ROOT)):sha(pins),'src/fpga/diagnostic/companion_diagnostic_core_body.svh':sha(ROOT/'src/fpga/diagnostic/companion_diagnostic_core_body.svh'),'tools/prepare_companion_physical_core.py':sha(Path(__file__))},'generatedSHA256':sha(dest),'physicalPorts':ports,'limits':'APF-compatible core boundary, defaults disabled, no production core replacement/QSF/SDC/map/fit/device. Full APF-top derivative and configured shipping entrypoint/initializer remain separate.'}
 (ROOT/'research/companion/diagnostic-target/physical-core-preparation.json').write_text(json.dumps(record,indent=2)+'\n');print('Prepared isolated APF-compatible diagnostic core; default disabled')
if __name__=='__main__':main()
