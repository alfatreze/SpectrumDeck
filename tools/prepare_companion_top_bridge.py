#!/usr/bin/env python3
"""Observe actual APF DSO terminal-result execution, no inferred host-idle bit."""
from prepare_companion_metadata_bridge import metadata_bridge
def top_bridge(source):
 base=metadata_bridge(source)
 anchor='module companion_metadata_bridge_cmd ('
 replacement='module companion_top_bridge_cmd (\noutput wire diagnostic_terminal_receipt,'
 assert base.count(anchor)==1
 added="\nassign diagnostic_terminal_receipt = (tstate == TARG_ST_WAITRESULT_DSO && target_0[31:16] == 16'h6F6B);\n"
 result=base.replace(anchor,replacement).replace('endmodule',added+'endmodule')
 assert result.replace(added,'').replace(replacement,anchor)==base
 return result
