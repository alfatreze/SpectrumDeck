#!/usr/bin/env python3
"""Record resolved supervisor sources and explicit unresolved physical boundaries.

Does not emit a QSF/SDC or certify a Pocket top. All paths/hashes must exist.
"""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 root='src/fpga/core/'
 modules=['companion_diagnostic_supervisor.sv','picovr32/picorv32.v','sprom.v','spram.v',
  'companion_diagnostic_pad.sv','cdc_mailbox.sv','companion_catalog_bus.sv','companion_catalog_display.sv',
  'companion_diagnostic_raster.sv','companion_diagnostic_bus.sv','companion_supervisor_adapter.sv',
  'companion_payload_reader.sv','companion_millisecond_clock.sv']
 subsystem=[root+n for n in modules]
 transport=[root+n for n in ['companion_transport_control.sv','companion_command_broker.sv','companion_command_mailbox.sv',
  'companion_payload_buffer.sv','companion_payload_mailbox.sv','reset_release.sv']]
 apf=['src/fpga/apf/'+n for n in ['apf_top.v','apf.qip','io_pad_controller.v','io_bridge_peripheral.v','common.v',
  'mf_datatable.v','mf_datatable.qip','mf_ddio_bidir_12.v','mf_ddio_bidir_12.qip','apf_constraints.sdc','build_id_gen.tcl']]
 firmware=['src/firmware/start.S','src/firmware/system.ld']+[f'src/companion/{n}.{ext}' for n in
  ['diagnostic_catalog_loop','diagnostic_loop','diagnostic_titles','diagnostic_input','diagnostic_application',
   'diagnostic_presentation','diagnostic_transport','catalog_transport','catalog_reader'] for ext in ['c','h']]+[
  'src/companion/diagnostic_catalog_registers.h','src/companion/diagnostic_presentation_registers.h','src/companion/diagnostic_transport_registers.h']
 groups={'resolved-supervisor-subsystem':subsystem,'tested-external-transport':transport,'unmodified-apf-boundary':apf,
  'firmware-library-not-shipping-entrypoint':firmware,'license-and-font':['assets/fonts/spectrumdeck-v1/tamzen-12-regular.bin','assets/fonts/spectrumdeck-v1/Tamzen-LICENSE.txt','NOTICE.md','SOURCE_PROJECTS.md']}
 result={'state':'supervisor-subsystem-resolved-physical-target-incomplete','topModule':'companion_diagnostic_supervisor',
  'groups':{g:{n:sha(ROOT/n) for n in paths} for g,paths in groups.items()},
  'toolSHA256':sha(Path(__file__)),
  'memory':{'rom':'00000000..00003fff synchronous 4096x32, immutable CRT reset vector','ram':'10000000..10003fff four4096x8 registered-address banks; measured packing remains open','unmapped':'zero response and sticky decode_fault; no memory alias','extension':'parent-owned selected/ready/data; synthetic probe markers only, shipping target must omit or specify'},
  'clocks':[
   {'domain':'bridge_clk','target':'APF clk_74a74.25MHz directly','consumers':'APF bridge, broker bridge CDC/payload writer, actual PAD receiver','gate':'fulltop wiring/effective clock and external I/O constraints'},
   {'domain':'pico','target':'dedicated7MHz generated PLL output','consumers':'Pico/ROM/RAM/bus/frontend/private reader/timebase/pad destination/status source','gate':'vendor output/global routing/netlist consumer clock audit; existing112/56/7 frozen IP is reference only'},
   {'domain':'pixel_clk','target':'12.288MHz +same-frequency90-degree APF clock output','consumers':'raster/registered glyph/control/RGB and APF DDIO','gate':'existing mf_audio_pll outputs12.288/3.072 both phase0, lacks required12.288MHz90 output; generate/review distinct IP before target build'}],
  'reset':'All transport/pad/display lifetime resets assert jointly; release synchronized locally. APF Reset Exit boot separation and occupied Reset Enter/quiescence not yet bound. Local cancellation is not hardware reset.',
  'constraints':'No SDC emitted. Preserve related generated clocks; normal checks on CPU/memory and posedge/negedge pixel pipeline. Protocol-specific bounded bundled-data paths and exact synchronizer-only exclusions require reviewed actual hierarchy; no blanket async groups or CPU MCP.',
  'physicalTargetGates':['core_top-compatible adapter/APF boot and bridge read mux/endian/buffer regions',
   'real PAD receiver through APF wrapper (subsystem input alone does not prove wire protocol)',
   'current-accepted-epoch host_finished/no-further-writes contract and stale completion/reset qualification',
   'explicit diagnostic slot/file-size/runtime entrypoint without probe markers or seeded fixture metadata',
   'generated7MHz/12.288MHz+90 IP and locally released joint lifetime reset',
   'safe cartridge/link/IR/PSRAM/SDRAM/SRAM/aux tieoffs, valid silent audio path',
   'source/QIP/initializer/license closure, effective SDC, active/static I/O and all clock/CDC coverage',
   'broader native256-byte copy/CRC/page/conversion/selection budgets and stack margins',
   'map memory/resources; report measured estimate before fit; allfour physical corners/packing/safety before assembly/device'],
  'productionAndFrozenInputsChanged':False,'quartusJobLaunched':False}
 dest=ROOT/'research/companion/diagnostic-target/supervisor-source-manifest.json'
 if dest.exists():raise SystemExit('Preserve existing manifest; choose a versioned path')
 dest.write_text(json.dumps(result,indent=2)+'\n');print('Recorded',sum(map(len,groups.values())),'verified sources; physical target remains incomplete')
if __name__=='__main__':main()
