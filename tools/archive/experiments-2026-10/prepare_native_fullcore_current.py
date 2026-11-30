#!/usr/bin/env python3
"""Freeze an isolated full-Spectrum transport measurement candidate, map first.

No source checkout/frozen reference edits, assembly, device or card deployment.
The linked protocol-exerciser firmware never commits guest launch permission.
"""
import hashlib,json,re,shutil,tarfile,tempfile
from pathlib import Path
from prepare_companion_bridge import derive
from prepare_t80_current_bank import cpu_transform, pack_transform, reg_transform
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    evidence=ROOT/'research/companion/diagnostic-target'
    qualified=json.loads((evidence/'signaltap-v13-preparation-a2.json').read_text())['inputSHA256']
    # The checkout previously retained the pre-optimization counter while the
    # qualified diagnostic used its frozen balanced copy. Refuse that regression.
    assert sha(ROOT/'src/fpga/core/companion_payload_buffer.sv')==qualified['core/companion_payload_buffer.sv'],'Require qualified balanced payload source'
    record=evidence/'native-fullcore-current-preparation-20261028.json'
    assert not record.exists(),'Preserve previous candidate records'
    proof=json.loads((evidence/'native-companion-island-results.json').read_text());assert proof['state']=='passed'
    changed=[n for n,h in proof['sourceSHA256'].items() if sha(ROOT/n)!=h]
    assert changed==['src/fpga/core/core_top.sv'],('Re-run linked integration proof for changed inputs',changed)
    cpu=Path(proof['build']);assert sha(cpu/'probe.hex')==proof['generatedSHA256']['probe.hex']
    guest=json.loads((evidence/'guest-launch-actual-t80-results.json').read_text());assert guest['state']=='passed'
    current_cpu=json.loads((evidence/'current-t80-bank-proof-results.json').read_text())
    assert current_cpu['state']=='passed-current-source-behavior-only'
    sdram=json.loads((ROOT/'build/ioctl-sdram-14mhz-test/results.json').read_text());assert sdram['state']=='passed'
    assert sdram['supervisorClockModel']['periodParentCycles']==8
    # Freeze the live checkout, not the stale A2/R19 package. Copy the complete
    # source tree so the QSF and nested QIPs cannot resolve into the workspace.
    base=ROOT
    before={str(p.relative_to(base)):sha(p) for p in (base/'src').rglob('*') if p.is_file()}
    assert len(before)>=250 and all(sha(base/n)==h for n,h in before.items())
    manifest={'upstreamCommit':shutil.which('git') and __import__('subprocess').check_output(
        ['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'workingTree':'dirty-current-source-snapshot','sourceSHA256':before,
        'candidateChanges':['Isolated full-core companion measurement binding','Current-source T80 per-bank ID16 experiment',
                            'Synthetic linked RV32I measurement firmware','Strict ordinary timing constraints']}
    out=Path(tempfile.mkdtemp(prefix='spectrumdeck-native-fullcore-current-',dir=ROOT/'build'))
    for n in before:
        p=out/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/n,p)
    path=out/'src/fpga/core/core_top.sv';s=path.read_text()
    def once(old,new):
        nonlocal s
        assert s.count(old)==1,old;s=s.replace(old,new)
    # Keep the actual guest, IOCTL pipeline and low9/PSG reference repairs.
    # Only its functional CPU reset gains the explicit launch interlock.
    once('.async_reset_n(guest_reset_n && !reset)', '.async_reset_n(guest_reset_n && !reset && integration_guest_reset_n)')
    # The protocol exerciser uses the exact RV32I/16KiB memories from the proof.
    once('.COMPRESSED_ISA(1)', '.COMPRESSED_ISA(0)')
    once('.ENABLE_IRQ(1)', '.ENABLE_IRQ(0)')
    once('.ENABLE_MUL(1)', '.ENABLE_MUL(0)');once('.ENABLE_DIV(1)', '.ENABLE_DIV(0)')
    once('.mem_ready(pico_mem_ready)', '.mem_ready(integration_selected ? integration_ready : pico_mem_ready)')
    once('    else begin\n      casex (pico_address)', '    else if(integration_selected)pico_mem_ready<=0;\n    else begin\n      casex (pico_address)')
    # Current checkout already uses 16KiB supervisor ROM and four work banks.
    a=s.index('// ROM - CPU code.');b=s.index('// CPU-owned registered byte port',a)
    region=s[a:b];assert region.count('.aw(12)')==2 and '.aw(13)' not in region
    once('wire mmio_read = pico_mem_valid && (pico_mem_wstrb == 0) &&',
         'wire mmio_read = pico_mem_valid && !integration_selected && (pico_mem_wstrb == 0) &&')
    # Match the actual active read mux, not its commented historical variant.
    anchor='    case (pico_address[31:28])'
    assert s.count(anchor)==1
    once(anchor,'    if(integration_selected)pico_mem_rd=integration_data;\n    else case (pico_address[31:28])')
    once('end else if (pico_mem_wstrb != 0 && pico_mem_valid) begin',
         'end else if (pico_mem_wstrb != 0 && pico_mem_valid && !integration_selected) begin')
    # These existing native fields become exclusively driven by the tested bus.
    fields=['ioctl_download_req','pico_ioctl_complete_ack','ioctl_size_req','ioctl_addr_h_req','ioctl_addr_l_req','ioctl_id_req','ioctl_index']
    for name in fields:
        s=re.sub(r'(?m)^([ \t]*)reg(\s+(?:\[[^\]]+\]\s*)?)'+name+r';',r'\1wire\2'+name+';',s)
        s=re.sub(r'(?m)^[ \t]*'+name+r'\s*<=.*\n','',s)
    for suffix in ['00','04','08','0c','10','20','24']:
        pattern=r"(?m)^[ \t]*32'h4000_00_"+suffix+r':[^\n]*\n'
        assert len(re.findall(pattern,s))==1,suffix;s=re.sub(pattern,'',s)
    # The source's native status/update consumer remains, but receives only
    # ordered CDC events whose catalog slot has been filtered out.
    a=s.index('core_bridge_cmd icb (');b=s.index('\n);',a)+3
    old=s[a:b];new=old.replace('core_bridge_cmd icb (','companion_native_bridge_cmd icb (\n .diagnostic_command_accepted(integration_accept),.diagnostic_command(integration_accepted_packet),\n .diagnostic_bridge_reset_n(integration_bridge_reset),.diagnostic_target_idle(integration_target_idle),\n .diagnostic_terminal_receipt(integration_terminal),.diagnostic_update_event(integration_update_event),\n .diagnostic_update_id(integration_update_id),.diagnostic_update_size(integration_update_size),')
    ports={'target_dataslot_read_s':'integration_flags[5]','target_dataslot_read_48_s':'integration_flags[4]',
           'target_dataslot_write_s':'integration_flags[3]','target_dataslot_write_48_s':'integration_flags[2]',
           'target_dataslot_getfile_s':'integration_flags[1]','target_dataslot_openfile_s':'integration_flags[0]',
           'target_dataslot_id_s':'integration_id','target_dataslot_slotoffset_s':'integration_offset',
           'target_dataslot_slotoffset_48_s':'integration_high','target_dataslot_bridgeaddr_s':'integration_base',
           'target_dataslot_length_s':'integration_length','target_buffer_param_struct':'integration_param',
           'target_buffer_resp_struct':'integration_resp','target_dataslot_ack_s':'','target_dataslot_done_s':'',
           'dataslot_update_s':'','dataslot_update_id_s':'','dataslot_update_size_s':'','o_ack_flag':'',
           'i_clk_sync':'clk_74a','supervisor_reset_n':'integration_bridge_reset','i_write_strobe':'integration_strobe','i_request_flag':"1'b0"}
    for port,value in ports.items():
        pattern=r'\.'+port+r'\s*\([^)]*\)';assert len(re.findall(pattern,new))==1,port
        new=re.sub(pattern,'.'+port+'('+value+')',new)
    s=s[:a]+new+s[b:]
    addition='''
// Isolated full-core transport MEASUREMENT binding; no deployable UI/launcher.
wire integration_selected,integration_ready,integration_error,integration_configured;
wire [31:0] integration_data,integration_pad;
wire integration_reserved,integration_legacy_active,integration_busy,integration_front_idle;
wire integration_native_fault,integration_guest_fault,integration_guest_run,integration_guest_reset_n;
wire integration_strobe,integration_accept,integration_bridge_reset,integration_target_idle,integration_terminal;
wire [197:0] integration_packet,integration_accepted_packet;
wire [15:0] integration_id,integration_high;wire [31:0] integration_offset,integration_base,integration_length,integration_param,integration_resp;
wire [5:0] integration_flags;
assign {integration_id,integration_offset,integration_high,integration_base,integration_length,integration_flags,integration_param,integration_resp}=integration_packet;
wire [197:0] integration_loader_packet={target_dataslot_id,target_dataslot_slotoffset,target_dataslot_slotoffset_48,
 target_dataslot_bridgeaddr,target_dataslot_length,target_dataslot_read,target_dataslot_read_48,
 target_dataslot_write,target_dataslot_write_48,target_dataslot_getfile,target_dataslot_openfile,target_buffer_param_struct,target_buffer_resp_struct};
wire integration_loader_idle=ioctl_state==0 && !ioctl_download && !ioctl_complete && !ioctl_download_req && !ioctl_old_download_req && !integration_legacy_active;
wire [31:0] integration_ticket;wire integration_companion;
reg integration_receipt;reg [32:0] integration_receipt_tag;
always @(posedge clk_74a or negedge integration_bridge_reset)begin
 if(!integration_bridge_reset)begin integration_receipt<=0;integration_receipt_tag<=0;end
 else if(integration_accept)begin integration_receipt<=0;integration_receipt_tag<={integration_companion,integration_ticket};end
 else if(integration_terminal)begin integration_receipt<=1;integration_receipt_tag<={integration_companion,integration_ticket};end
end
wire integration_host_finished=integration_receipt && integration_receipt_tag=={integration_companion,integration_ticket};
// Assumption retained from the measured diagnostic: host payload writes end
// before its current-command terminal response; hardware cannot prove no late write.
wire integration_update_event;wire [15:0] integration_update_id;wire [31:0] integration_update_size;
wire integration_update_valid,integration_update_overflow;wire [15:0] integration_slot;wire [31:0] integration_size;
wire integration_catalog_update;wire [15:0] integration_catalog_slot;wire [31:0] integration_catalog_size;
companion_update_event_channel integration_updates(clk_74a,integration_bridge_reset,integration_update_event,
 integration_update_id,integration_update_size,clk_pico,pico_reset_n,1'b1,
 integration_update_valid,integration_slot,integration_size,integration_update_overflow);
companion_slot_update_router #(.CATALOG_ENABLED(1),.CATALOG_SLOT(16'h0345)) integration_router(
 integration_update_valid,integration_slot,integration_size,dataslot_update_s,dataslot_update_id_s,dataslot_update_size_s,
 integration_catalog_update,integration_catalog_slot,integration_catalog_size);
companion_native_integration_island #(.NATIVE_WINDOW(24'h400000),.TRANSPORT_WINDOW(24'h500000),
 .OWNER_WINDOW(24'h530000),.GUEST_WINDOW(24'h540000),.BUFFER_BASE(32'h60000000),.CLOCK_HZ(14000000)) integration(
 .cpu_clk(clk_pico),.reset_n(pico_reset_n),.bridge_clk(clk_74a),.bridge_reset_n(integration_bridge_reset),.guest_clk(clk_sys),
 .cpu_address(pico_address),.cpu_data(pico_mem_wr),.cpu_strobes(pico_mem_wstrb),.cpu_valid(pico_mem_valid),
 .selected(integration_selected),.ready(integration_ready),.read_data(integration_data),.error(integration_error),.configured(integration_configured),
 .pad_word(cont1_key),.sampled_pad(integration_pad),
 .loader_idle(integration_loader_idle),.loader_download(ioctl_download),.loader_complete(ioctl_complete),.loader_error(ioctl_error),
 .loader_strobe(bridge_wstrb),.loader_packet(integration_loader_packet),
 .loader_lifetime(ioctl_download_req || ioctl_state!=0 || ioctl_download || ioctl_complete),
 .loader_received(o_ack_flag),.loader_ack(target_dataslot_ack_s),.loader_done(target_dataslot_done_s),.loader_result_error(target_dataslot_err_s),
 .native_request(ioctl_download_req),.native_ack(pico_ioctl_complete_ack),.native_size(ioctl_size_req),.native_low(ioctl_addr_l_req),
 .native_high(ioctl_addr_h_req),.native_slot(ioctl_id_req),.native_index(ioctl_index),
 .reserved(integration_reserved),.legacy_active(integration_legacy_active),.busy(integration_busy),.front_idle(integration_front_idle),
 .native_fault(integration_native_fault),.guest_fault(integration_guest_fault),.guest_run(integration_guest_run),.guest_reset_n(integration_guest_reset_n),
 .bridge_strobe(integration_strobe),.bridge_packet(integration_packet),.actual_accept(integration_accept),.actual_packet(integration_accepted_packet),
 .target_idle(integration_target_idle),.bridge_done(target_dataslot_done),.bridge_error(target_dataslot_err),.host_finished(integration_host_finished),
 .external_fault(integration_update_overflow),.bridge_ticket(integration_ticket),.bridge_companion(integration_companion),
 .bridge_write(bridge_wr),.bridge_address(bridge_addr),.bridge_data(bridge_wr_data));
// Read-only probe observer extension; CPU writes are deliberately inert on FPGA.
// It is not a bridge payload bank. No test marker grants guest permission.
'''
    # Observer bank supplies coherent pad/time while exposing no release action.
    once('    if(integration_selected)pico_mem_rd=integration_data;',
         "    if(pico_address[31:8]==24'h600000)pico_mem_rd=pico_address[7:0]==8'h10 ? integration_pad:32'b0;\n    else if(integration_selected)pico_mem_rd=integration_data;")
    once('        default: pico_mem_ready <= 0;',"        32'h600000xx: pico_mem_ready <= ~pico_mem_ready & pico_mem_valid;\n        default: pico_mem_ready <= 0;")
    assert s.count('\nendmodule')==1;s=s.replace('\nendmodule',addition+'\nendmodule')
    path.write_text(s)
    # Apply the proven per-bank ID16 transform to the actual T80 entity used
    # underneath T80pa. This remains a diagnostic candidate delta pending map.
    t80=out/'src/fpga/core/T80/T80.vhd'
    t80reg=out/'src/fpga/core/T80/T80_Reg.vhd'
    t80pack=out/'src/fpga/core/T80/T80_Pack.vhd'
    t80reg.write_text(reg_transform(t80reg.read_text()))
    t80pack.write_text(pack_transform(t80pack.read_text()))
    t80.write_text(cpu_transform(t80.read_text()))
    # Port-only derivative of the frozen APF fork, with exact execution events.
    original=(base/'src/fpga/core/core_bridge_cmd.v').read_text();bridge=derive(original)
    bridge=bridge.replace('module companion_core_bridge_cmd (','module companion_native_bridge_cmd (\noutput wire diagnostic_terminal_receipt,diagnostic_update_event,\noutput wire [15:0] diagnostic_update_id,output wire [31:0] diagnostic_update_size,')
    bridge=bridge.replace('endmodule',"assign diagnostic_terminal_receipt=(tstate==TARG_ST_WAITRESULT_DSO && target_0[31:16]==16'h6f6b);\nassign diagnostic_update_event=(hstate==ST_PARSE && host_cmd==16'h008a);\nassign diagnostic_update_id=host_20[15:0];assign diagnostic_update_size=host_24;\nendmodule")
    (out/'src/fpga/core/companion_native_bridge_cmd.v').write_text(bridge)
    modules=['companion_native_integration_island','companion_native_ioctl_bus','companion_guest_launch_bus','companion_guest_launch_control',
      'companion_legacy_command_adapter','companion_transport_control','companion_command_broker','companion_command_mailbox','companion_payload_mailbox',
      'companion_payload_buffer','companion_payload_reader','companion_supervisor_adapter','companion_diagnostic_bus','companion_diagnostic_pad',
      'companion_millisecond_clock','companion_slot_update_router','companion_update_event_channel']
    for n in modules:
        source=ROOT/'src/fpga/core'/(n+'.sv');key='core/'+n+'.sv'
        # The own-grant frontend repair is independently proved in the linked
        # CPU test; every other shared V13 component retains its qualified bytes.
        if key in qualified and n!='companion_supervisor_adapter':assert sha(source)==qualified[key],('Unreviewed shared-component delta',n)
        shutil.copy2(source,out/'src/fpga/core'/(n+'.sv'))
    # Retain all guest IP; use the separately generated/reviewed 14MHz third PLL output.
    for p in (ROOT/'build/diagnostic-14mhz-pll/generated').iterdir():
        if p.suffix in ['.v','.qip','.cmp','.sopcinfo']:
            dst=out/'src/fpga/core/spectrumdeck_main_pll'/p.name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dst)
            if p.suffix=='.qip':
                t=dst.read_text();t=re.sub(r'^set_global_assignment -library "spectrumdeck_main_pll" -name QIP_FILE.*\n','',t,flags=re.M);dst.write_text(t)
    qsf=out/'src/fpga/ap_core.qsf';q=qsf.read_text();q=q.replace('set_global_assignment -name VERILOG_FILE core/core_bridge_cmd.v','set_global_assignment -name VERILOG_FILE core/companion_native_bridge_cmd.v')
    q+='\n'+''.join('set_global_assignment -name SYSTEMVERILOG_FILE core/'+n+'.sv\n' for n in modules)
    q+='\n'.join(l for l in (ROOT/'build/diagnostic-export-v11/project/diagnostic.qsf').read_text().splitlines() if 'POWER_UP_LEVEL LOW' in l)+'\n'
    qsf.write_text(q)
    # Start strictly: ordinary CPU/PSG/FDC/SPI paths, no inherited hierarchy MCP
    # or blanket asynchronous group. Map review will bind only proven CDC/reset scopes.
    constraints=out/'src/fpga/core/core_constraints.sdc';old=constraints.read_text();anchor='# Keep all outputs derived from clk_74a related'
    assert old.count(anchor)==1;constraints.write_text(old[:old.index(anchor)]+'\nderive_clock_uncertainty\n# Initial integration map: all functional/CDC paths ordinary; no timing-closure claim.\n')
    shutil.copy2(cpu/'probe.hex',out/'src/firmware/firmware.hex')
    (out/'MEASUREMENT_ONLY.json').write_text(json.dumps({'kind':'isolated-full-Spectrum-transport-measurement','purpose':'Physical characterization of shared native/companion plumbing with full guest hardware retained','firmware':'Linked finite RV32I protocol exerciser, requires synthetic host fixtures; never commits guest launch','notForDeployment':True,'knownGates':['No product UI/native boot/media qualification','Native pending update consumer remains latest snapshot','External SPI/memory/PAD timing/no-late-write contracts remain device/release gates','Full guest CPU/FDC ordinary timing failures retained for review'],'configuration':{'nativeWindow':'400000','transportWindow':'500000','ownerWindow':'530000','guestWindow':'540000','observerWindow':'600000','catalogSlot':'0345','bufferBase':'60000000','clockHz':14000000}},indent=2)+'\n')
    after={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='quartus-input-manifest.json'}
    manifest['sourceSHA256']=after;manifest['candidateChanges']=['Isolated full-core shared-native/companion measurement export; strict ordinary constraints; no deployment']
    (out/'build').mkdir(parents=True,exist_ok=True)
    (out/'build/quartus-input-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    archive=ROOT/'build/native-fullcore-current-inputs-20261028.tar.gz';assert not archive.exists()
    with tarfile.open(archive,'w:gz') as t:
        for n in after:t.add(out/n,arcname=n)
        t.add(out/'build/quartus-input-manifest.json',arcname='build/quartus-input-manifest.json')
    assert all(sha(base/n)==h for n,h in before.items())
    report={'state':'prepared-for-source-review-not-map','candidate':str(out),'sourceSHA256':after,'archive':str(archive),'archiveSHA256':sha(archive),
      'baseSourceSHA256':before,'CPUProofSHA256':sha(evidence/'native-companion-island-results.json'),
      'guestCPUProofSHA256':sha(evidence/'guest-launch-actual-t80-results.json'),'sdramProofSHA256':sha(ROOT/'build/ioctl-sdram-14mhz-test/results.json'),
      'currentT80BehaviorProofSHA256':sha(evidence/'current-t80-bank-proof-results.json'),
      'integrationSourceDeltaFromCPUProof':changed,'toolSHA256':sha(Path(__file__)),
      'limits':'Isolated source package only. Measurement firmware, never guest commit. Not map- or fit-ready until current source, clock, CDC/reset, memory and ordinary-path review passes.'}
    record.write_text(json.dumps(report,indent=2)+'\n');print(out);print('Frozen inputs:',len(after),'archive SHA256:',report['archiveSHA256'])
if __name__=='__main__':main()
