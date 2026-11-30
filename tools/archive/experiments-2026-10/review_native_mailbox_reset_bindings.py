#!/usr/bin/env python3
"""Bind reviewed nonaudio mailbox reset paths to frozen top and fitted inventory.

Exact source-anchor check, not a general elaborator or physical CDC acceptance.
"""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ev=ROOT/'research/companion/diagnostic-target';prep=json.loads((ev/'native-joint-r2-preparation.json').read_text());base=Path(prep['candidate']);inputs=prep['sourceSHA256']
 for n,h in inputs.items():assert sha(base/n)==h,n
 inventory=json.loads((ev/'native-joint-r2-physical-mailbox-inventory.json').read_text())
 assert sha(base/'build/quartus-input-manifest.json')==inventory['sourceManifestSHA256']
 assert sha(base/'src/fpga/core/cdc_mailbox.sv')==inventory['mailboxRTL_SHA256']
 reviewed={
 'core_top.sv':['reset_release supervisor_release(.clk(clk_pico), .async_reset_n(reset_n), .reset_n(pico_reset_n));','reset_release controller_release(.clk(clk_74a), .async_reset_n(reset_n), .reset_n(controller_reset_n));','.diagnostic_bridge_reset_n(integration_bridge_reset)', '.cpu_clk(clk_pico),.reset_n(pico_reset_n),.bridge_clk(clk_74a),.bridge_reset_n(integration_bridge_reset)', '.src_clk(clk_74a), .src_reset_n(controller_reset_n)', '.dst_clk(clk_pico), .dst_reset_n(pico_reset_n)', 'companion_update_event_channel integration_updates(clk_74a,integration_bridge_reset,integration_update_event', '.i_clk_sync(clk_74a)', '.supervisor_reset_n(integration_bridge_reset)'],
 'companion_native_bridge_cmd.v':['reset_release bridge_release(.clk(clk), .async_reset_n(reset_n), .reset_n(bridge_reset_n));','assign diagnostic_bridge_reset_n = bridge_reset_n;', '.supervisor_reset_n(supervisor_reset_n), .bridge_reset_n(bridge_reset_n)'],
 'companion_native_integration_island.sv':['cpu_clk,reset_n,bridge_clk,bridge_reset_n,legacy_offer','companion_diagnostic_pad pad(bridge_clk,bridge_reset_n,pad_word,cpu_clk,reset_n,sampled_pad);'],
 'companion_transport_control.sv':['companion_command_mailbox command_link(supervisor_clk,supervisor_reset_n,bridge_clk,bridge_reset_n,','companion_payload_mailbox result_link(bridge_clk,bridge_reset_n,supervisor_clk,supervisor_reset_n,','cdc_mailbox #(.WIDTH(33)) drain_link(bridge_clk,bridge_reset_n,send_drain,drain_ready,drain_tag,','supervisor_clk,supervisor_reset_n,drain_valid,!busy,drain_message);'],
 'companion_command_mailbox.sv':['.src_clk(supervisor_clk),.src_reset_n(supervisor_reset_n)', '.dst_clk(bridge_clk),.dst_reset_n(bridge_reset_n)', '.src_clk(bridge_clk),.src_reset_n(bridge_reset_n)', '.dst_clk(supervisor_clk),.dst_reset_n(supervisor_reset_n)'],
 'companion_payload_mailbox.sv':['.src_clk(bridge_clk),.src_reset_n(bridge_reset_n)','.dst_clk(supervisor_clk),.dst_reset_n(supervisor_reset_n)','.src_clk(supervisor_clk),.src_reset_n(supervisor_reset_n)','.dst_clk(bridge_clk),.dst_reset_n(bridge_reset_n)'],
 'companion_diagnostic_pad.sv':['.src_clk(bridge_clk),.src_reset_n(bridge_reset_n)', '.dst_clk(supervisor_clk),.dst_reset_n(supervisor_reset_n)'],
 'companion_update_event_channel.sv':['cdc_mailbox #(.WIDTH(48)) updates(bridge_clk,bridge_reset_n,pending,ready,packet,','cpu_clk,cpu_reset_n,update_valid,event_take,{update_slot,update_size});'],
 'controller_snapshot.sv':['.src_clk(src_clk), .src_reset_n(src_reset_n)', '.dst_clk(dst_clk), .dst_reset_n(dst_reset_n)'],
 'reset_release.sv':["always @(posedge clk or negedge async_reset_n)","if (!async_reset_n) release_pipe <= 3'b000;", "else release_pipe <= {release_pipe[1:0], 1'b1};",'assign reset_n = release_pipe[2];']}
 for name,anchors in reviewed.items():
  text=(base/'src/fpga/core'/name).read_text()
  for anchor in anchors:assert anchor in text,(name,anchor)
 groups=[]
 for g in inventory['groups']:
  if 'audio_mixer:' in g['scope'] or g['sameClock']:continue
  controller='controller_snapshot:' in g['scope']
  groups.append({'scope':g['scope'],'sourceClock':g['sourceClock'],'destinationClock':g['destinationClock'],'sourcePhysicalBits':g['physicalSourceBits'],'destinationPhysicalBits':g['physicalCaptureBits'],'bridgeReset':'controller_reset_n' if controller else 'integration_bridge_reset = icb.bridge_reset_n','supervisorReset':'pico_reset_n','commonAsynchronousAssertionRoot':'icb.reset_n -> core_top.reset_n','release':'three local rising edges via reset_release, independently per clock','status':'source-binding-only-physical-protocol-review-pending'})
 assert len(groups)==8
 result={'state':'eight-nonaudio-source-reset-bindings-reviewed-not-CDC-acceptance','groups':groups,'sameClockCommandBox':'clk74a at both ports; same exported bridge reset, keep ordinary timing','sourceSHA256':{n:sha(base/'src/fpga/core'/n) for n in reviewed},'inventorySHA256':sha(ev/'native-joint-r2-physical-mailbox-inventory.json'),'toolSHA256':sha(Path(__file__)),'limits':['Common reset assertion wiring is not electrical pulse-width/recovery/removal or occupied-reset qualification.','Joint host reset discards local ownership; host no-late-write behavior remains external and unproven.','Bundled max delay, payload hold/acknowledgement lifetime, first-stage synchronizers, downstream timing and exact fitted reset endpoints require separate physical comparison.','No exceptions or clock groups generated/adopted; different clock names do not imply unrelated clock ancestry.','The 16-bit controller_snapshot is button input, not a display mailbox.']}
 (ev/'native-joint-r2-mailbox-reset-bindings.json').write_text(json.dumps(result,indent=2)+'\n');print(result['state'])
if __name__=='__main__':main()
