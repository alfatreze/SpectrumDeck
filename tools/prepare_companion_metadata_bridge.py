#!/usr/bin/env python3
"""Diagnostic-only observations of actual APF metadata execution/write edges."""
from prepare_companion_lifetime_bridge import lifetime_bridge

def metadata_bridge(source):
    base = lifetime_bridge(source)
    anchor = 'module companion_lifetime_bridge_cmd ('
    replacement = '''module companion_metadata_bridge_cmd (
output wire diagnostic_slot_update,
output wire [15:0] diagnostic_slot_id,
output wire [31:0] diagnostic_slot_size,
output wire diagnostic_table_write,'''
    assert base.count(anchor) == 1
    result = base.replace(anchor, replacement)
    added = '''
// Observe execution, not the acknowledged/possibly coalesced status level.
assign diagnostic_slot_update = (hstate == ST_PARSE && host_cmd == 16'h008A);
assign diagnostic_slot_id = host_20[15:0];
assign diagnostic_slot_size = host_24;
assign diagnostic_table_write = b_datatable_wren;
'''
    assert result.count('endmodule') == 1
    result = result.replace('endmodule', added + 'endmodule')
    assert result.replace(added, '').replace(replacement, anchor) == base
    return result
