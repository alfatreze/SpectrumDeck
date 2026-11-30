#!/usr/bin/env python3
"""Full APF wrapper elaboration with explicit simulation-only interface models."""
import hashlib,json,subprocess
from pathlib import Path
from prepare_apf_pad_sim import adapt as pad_adapt
from prepare_apf_spi_sim import adapt as spi_adapt
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=ROOT/'build/companion-apf-interface-test';out.mkdir(parents=True,exist_ok=True)
 base=ROOT/'build/companion-physical-core-test';record=json.loads((ROOT/'research/companion/diagnostic-target/physical-core-results.json').read_text())
 for n,h in record['sourceSHA256'].items():
  # The core body was already passed; preparation regenerates identical header.
  assert sha(ROOT/n)==h,n
 (out/'pad-sim.v').write_text(pad_adapt((ROOT/'src/fpga/apf/io_pad_controller.v').read_text()))
 (out/'spi-sim.v').write_text(spi_adapt((ROOT/'src/fpga/apf/io_bridge_peripheral.v').read_text()))
 (out/'mf-ddio-interface.v').write_text('module mf_ddio_bidir_12(input oe,input [11:0] datain_h,datain_l,input outclock,inout [11:0] padio); assign padio=12\'hzzz; endmodule\n')
 # Test-only relocation of inherited DDIO wire declarations, exact inverse.
 apf=(ROOT/'src/fpga/diagnostic/companion_diagnostic_apf_top.v').read_text()
 original=apf;declarations=['wire    [11:0]  scal_ddio_12;\n','wire    [3:0]   scal_ddio_ctrl;\n']
 for declaration in declarations:assert apf.count(declaration)==1;apf=apf.replace(declaration,'')
 insertion=''.join(declarations);anchor='mf_ddio_bidir_12 isco (';assert apf.count(anchor)==1
 apf=apf.replace(anchor,insertion+anchor)
 inverse=apf.replace(insertion+anchor,anchor).replace('assign scal_vid =',declarations[0]+'assign scal_vid =').replace('assign scal_vs =',declarations[1]+'assign scal_vs =')
 assert inverse==original
 (out/'apf-sim.v').write_text(apf)
 # Clock/table models from the positive core fixture. No run or behavior claim.
 models=(ROOT/'tests/tb_companion_physical_core.sv').read_text().split('module tb_companion_physical_core;')[0]
 (out/'models.v').write_text(models)
 names=list(record['sourceSHA256'])+['src/fpga/diagnostic/companion_diagnostic_apf_top.v','tools/prepare_companion_apf_top.py','tools/prepare_apf_pad_sim.py','tools/prepare_apf_spi_sim.py','tools/test_companion_apf_interface.py']
 rtl=[n for n in names if n.startswith('src/fpga/core/') and n.endswith(('.sv','.v')) and n!='src/fpga/core/core_bridge_cmd.v']
 rtl += [n for n in names if n.startswith('src/fpga/diagnostic/') and n.endswith('.sv') and n!='src/fpga/diagnostic/companion_diagnostic_clocks.sv']
 rtl=list(dict.fromkeys(rtl))
 run=subprocess.run(['iverilog','-g2012','-I',str(base),'-s','companion_diagnostic_apf_top','-o',str(out/'interface.vvp'),str(out/'apf-sim.v'),str(base/'bridge-at-run.v'),str(out/'models.v'),str(out/'pad-sim.v'),str(out/'spi-sim.v'),str(out/'mf-ddio-interface.v'),'src/fpga/apf/common.v',*rtl],cwd=ROOT,capture_output=True,text=True)
 (out/'compile.log').write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 evidence={'state':'elaborated-only','result':run.stdout+run.stderr,'sourceSHA256':{n:sha(ROOT/n) for n in dict.fromkeys(names)},'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.v','.log']},'limits':'Full inherited APF wrapper port connectivity with exact-reversible DDIO declaration relocation and declaration-adapted original SPI/PAD, explicit ideal PLL clocks/model table and inert DDIO interface placeholder. No runtime simulation/PHY/DDIO/PLL/physical/electrical/vendor/startup/device qualification. Inherited12-bit DDIO padding/pruning warnings retained.'}
 (ROOT/'research/companion/diagnostic-target/apf-interface-results.json').write_text(json.dumps(evidence,indent=2)+'\n');print('PASS full APF wrapper interface elaboration (models, no physical proof)');print(run.stderr)
if __name__=='__main__':main()
