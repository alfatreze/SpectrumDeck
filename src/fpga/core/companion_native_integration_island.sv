// SPDX-License-Identifier: MIT
// One supervisor's isolated native/companion bus + transport composition.
// Parent retains the CPU/ROM/RAM, actual native IOCTL FSM/guest RAM, APF decoder,
// physical pins and guest peripherals. Explicit target windows only; joint reset.
module companion_native_integration_island #(
 parameter [23:0] NATIVE_WINDOW=0,TRANSPORT_WINDOW=0,OWNER_WINDOW=0,GUEST_WINDOW=0,
 parameter [31:0] BUFFER_BASE=0,parameter integer CLOCK_HZ=0
)(
 input wire cpu_clk,reset_n,bridge_clk,bridge_reset_n,guest_clk,
 input wire [31:0] cpu_address,cpu_data,input wire [3:0] cpu_strobes,input wire cpu_valid,
 output wire selected,ready,output wire [31:0] read_data,output wire error,configured,
 input wire [31:0] pad_word,output wire [31:0] sampled_pad,
 input wire loader_idle,loader_download,loader_complete,input wire [2:0] loader_error,
 input wire loader_strobe,input wire [197:0] loader_packet,input wire loader_lifetime,
 output wire loader_received,loader_ack,loader_done,output wire [2:0] loader_result_error,
 output wire native_request,native_ack,output wire [31:0] native_size,native_low,
 output wire [15:0] native_high,native_slot,output wire [7:0] native_index,
 output wire reserved,legacy_active,busy,front_idle,native_fault,guest_fault,
 output wire guest_run,guest_reset_n,
 output wire bridge_strobe,output wire [197:0] bridge_packet,
 input wire actual_accept,input wire [197:0] actual_packet,
 input wire target_idle,bridge_done,input wire [2:0] bridge_error,input wire host_finished,external_fault,
 output wire [31:0] bridge_ticket,output wire bridge_companion,
 input wire bridge_write,input wire [31:0] bridge_address,bridge_data
);
 wire native_selected=cpu_address[31:8]==NATIVE_WINDOW;
 wire owner_selected=cpu_address[31:8]==OWNER_WINDOW;
 wire transport_selected=cpu_address[31:8]==TRANSPORT_WINDOW;
 wire guest_selected=cpu_address[31:8]==GUEST_WINDOW;
 wire clock_ok;wire [31:0] milliseconds;
 assign configured=NATIVE_WINDOW!=0 && TRANSPORT_WINDOW!=0 && OWNER_WINDOW!=0 && GUEST_WINDOW!=0 &&
  NATIVE_WINDOW!=TRANSPORT_WINDOW && NATIVE_WINDOW!=OWNER_WINDOW && NATIVE_WINDOW!=GUEST_WINDOW &&
  TRANSPORT_WINDOW!=OWNER_WINDOW && TRANSPORT_WINDOW!=GUEST_WINDOW && OWNER_WINDOW!=GUEST_WINDOW &&
  BUFFER_BASE!=0 && BUFFER_BASE[1:0]==0 && clock_ok;
 assign selected=configured && (native_selected || owner_selected || transport_selected || guest_selected);
 wire native_ready,native_error,guest_ready,guest_error,bus_ready,bus_error;
 wire [31:0] native_data,guest_data,bus_data;
 assign ready=(native_selected || owner_selected)?native_ready:guest_selected?guest_ready:transport_selected?bus_ready:1'b0;
 assign read_data=(native_selected || owner_selected)?native_data:guest_selected?guest_data:bus_data;
 assign error=(native_selected || owner_selected)?native_error:guest_selected?guest_error:bus_error;
 wire front_offer,front_ready,front_flight,front_failed,front_status;
 wire [197:0] front_packet;wire [31:0] front_ticket;wire [8:0] front_bytes;wire [2:0] front_error;
 wire lg,cg,reject,accepted,exhausted;wire [31:0] accepted_ticket;
 wire legacy_busy,legacy_offer,legacy_take,legacy_release;wire [197:0] legacy_packet;
 wire [31:0] legacy_release_ticket;
 wire rvalid,release_received,stale_release,cidle,drain_ready,drain_valid,owned,payload_complete;
 wire [31:0] rticket;wire [8:0] rbytes;wire [2:0] rerror;
 wire front_take,front_release;wire [31:0] front_release_ticket;
 wire [31:0] bticket;wire bowner;wire [5:0] word_addr;wire [31:0] word_data;
 assign bridge_ticket=bticket;assign bridge_companion=bowner;
 companion_native_ioctl_bus native_bus(cpu_clk,reset_n,native_selected && configured,owner_selected && configured,cpu_valid,
  cpu_address[7:0],cpu_data,cpu_strobes,native_ready,native_data,native_error,
  loader_idle,loader_download,loader_complete,loader_error,busy,front_idle,front_offer,
  reserved,native_fault,native_request,native_ack,native_size,native_low,native_high,native_slot,native_index);
 companion_legacy_command_adapter legacy(cpu_clk,reset_n,loader_strobe,loader_packet,loader_lifetime,
  legacy_busy,legacy_offer,legacy_packet,lg,accepted,busy,loader_received,loader_ack,loader_done,loader_result_error,
  rvalid,rticket,rerror,legacy_take,legacy_release,release_received,legacy_release_ticket,legacy_active);
 companion_transport_control #(.BUFFER_BASE(BUFFER_BASE)) transport(
  cpu_clk,reset_n,bridge_clk,bridge_reset_n,legacy_offer,legacy_busy || reserved,legacy_packet,
  front_offer,front_packet,lg,cg,reject,busy,accepted,accepted_ticket,exhausted,
  bridge_strobe,bridge_packet,actual_accept,actual_packet,target_idle,bridge_done,bridge_error,host_finished,
  bridge_write,bridge_address,bridge_data,word_addr,word_data,
  rvalid,legacy_take || front_take,rticket,rbytes,rerror,
  legacy_release || front_release,legacy_release?legacy_release_ticket:front_release_ticket,
  release_received,stale_release,cidle,drain_ready,drain_valid,owned,payload_complete,bticket,bowner);
 wire bus_submit,bus_cancel,bus_ack;wire [31:0] bus_ack_ticket;
 wire [15:0] bus_slot;wire [47:0] bus_offset;wire [8:0] bus_bytes;
 wire read_request,read_ready,read_valid,read_consume,read_failed;wire [31:0] read_ticket;
 wire [8:0] read_offset;wire [7:0] byte_data;
 companion_diagnostic_bus bus(cpu_clk,reset_n,transport_selected && configured,cpu_valid,cpu_address[7:0],cpu_data,cpu_strobes,
  bus_ready,bus_data,bus_error,bus_submit,front_ready,bus_slot,bus_offset,bus_bytes,
  front_idle,front_flight,front_failed,front_status,front_ticket,front_bytes,front_error,
  bus_cancel,bus_ack,bus_ack_ticket,read_request,read_ready,read_ticket,read_offset,
  read_valid,read_consume,byte_data,read_failed,clock_ok,milliseconds);
 companion_supervisor_adapter #(.BUFFER_BASE(BUFFER_BASE)) frontend(
  cpu_clk,reset_n,bus_submit,front_ready,bus_slot,bus_offset,bus_bytes,front_offer,front_packet,cg,reject,busy,accepted,accepted_ticket,
  front_flight,front_failed,front_idle,rvalid,rticket,rbytes,rerror,front_status,front_ticket,front_bytes,front_error,
  bus_cancel,bus_ack,bus_ack_ticket,front_take,front_release,front_release_ticket,release_received,
  read_request,read_ready,read_ticket,read_offset,read_valid,read_consume,byte_data,read_failed,word_addr,word_data);
 companion_diagnostic_pad pad(bridge_clk,bridge_reset_n,pad_word,cpu_clk,reset_n,sampled_pad);
 companion_millisecond_clock #(.CLOCK_HZ(CLOCK_HZ)) timebase(cpu_clk,reset_n,clock_ok,milliseconds);
 companion_guest_launch_bus guest(cpu_clk,reset_n,guest_clk,guest_selected && configured,cpu_valid,cpu_address[7:0],cpu_data,cpu_strobes,
  guest_ready,guest_data,guest_error,!busy && loader_idle && !reserved && front_idle,external_fault || native_fault,guest_run,guest_reset_n,guest_fault);
endmodule
