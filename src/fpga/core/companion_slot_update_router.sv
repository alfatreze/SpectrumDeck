// SPDX-License-Identifier: MIT
// Policy-only integration component, not instantiated by production core_top.
// Input is an ALREADY coherent supervisor-domain APF update snapshot. This is
// neither a CDC nor a queue: output valid follows the source level exactly.
// Native firmware treats unknown slots as media, so the explicitly configured
// catalog slot must be withheld from it. No production slot is allocated here.
// Disabled routing preserves all native updates. Consumer ACK/pending storage
// and upstream snapshot/event coalescing remain separate contracts.
module companion_slot_update_router #(
 parameter CATALOG_ENABLED=0,parameter [15:0] CATALOG_SLOT=16'b0
)(
 input wire update_valid,input wire [15:0] update_slot,input wire [31:0] update_size,
 output wire native_valid,output wire [15:0] native_slot,output wire [31:0] native_size,
 output wire catalog_valid,output wire [15:0] catalog_slot,output wire [31:0] catalog_size
);
 wire catalog=CATALOG_ENABLED && update_slot==CATALOG_SLOT;
 assign native_valid=update_valid && !catalog;
 assign catalog_valid=update_valid && catalog;
 assign native_slot=native_valid?update_slot:16'b0;
 assign native_size=native_valid?update_size:32'b0;
 assign catalog_slot=catalog_valid?update_slot:16'b0;
 assign catalog_size=catalog_valid?update_size:32'b0;
endmodule
