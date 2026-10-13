// Physical adapter boundary for catalog metadata. No default slot allocation.
// Parent connects actual exported APF signals and exclusive read-only table port.
// Both resets share the cold transport lifetime; APF Reset Enter is not cold reset.
module companion_diagnostic_catalog_metadata #(
 parameter SLOT_CONFIGURED=0,
 parameter [15:0] CATALOG_SLOT=0
)(
 input wire bridge_clk, bridge_reset_n, allcomplete, table_write, slot_update,
 input wire [15:0] update_id,
 input wire [31:0] update_size,
 output wire [9:0] table_address,
 input wire [31:0] table_q,
 input wire cpu_clk, cpu_reset_n,
 output wire cpu_resolved,cpu_present,cpu_duplicate,
 output wire [47:0] cpu_size_bytes,
 output wire [31:0] cpu_epoch
);
 wire changed,resolved,present,duplicate;
 wire [47:0] size_bytes;wire [31:0] epoch;
 companion_catalog_metadata acquisition(
 .clk(bridge_clk),.reset_n(bridge_reset_n),.configured(SLOT_CONFIGURED!=0),
 .catalog_slot(CATALOG_SLOT),.allcomplete(allcomplete),.table_write(table_write),
 .slot_update(slot_update),.update_id(update_id),.update_size(update_size),
 .table_address(table_address),.table_q(table_q),.changed(changed),
 .resolved(resolved),.present(present),.duplicate(duplicate),.size_bytes(size_bytes),.epoch(epoch));
 companion_catalog_metadata_link crossing(
 .bridge_clk(bridge_clk),.bridge_reset_n(bridge_reset_n),.changed(changed),
 .resolved(resolved),.present(present),.duplicate(duplicate),.size_bytes(size_bytes),.epoch(epoch),
 .cpu_clk(cpu_clk),.cpu_reset_n(cpu_reset_n),.cpu_resolved(cpu_resolved),
 .cpu_present(cpu_present),.cpu_duplicate(cpu_duplicate),.cpu_size_bytes(cpu_size_bytes),.cpu_epoch(cpu_epoch));
endmodule
