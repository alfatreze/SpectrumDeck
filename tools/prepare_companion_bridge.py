#!/usr/bin/env python3
"""Generate an opt-in diagnostic bridge copy; never edit production APF inputs."""
import argparse
from pathlib import Path

PORTS = '''output wire diagnostic_command_accepted,
output wire [197:0] diagnostic_command,
output wire diagnostic_bridge_reset_n,
output wire diagnostic_target_idle,
'''
ASSIGNS = '''
// Local target queue/FSM observation only: this is NOT host idle or drain.
assign diagnostic_command_accepted = command_valid;
assign diagnostic_command = bridge_command;
assign diagnostic_bridge_reset_n = bridge_reset_n;
assign diagnostic_target_idle = bridge_reset_n && tstate == TARG_ST_IDLE &&
    !status_setup_done_queue && !target_dataslot_read_queue &&
    !target_dataslot_read_48_queue && !target_dataslot_write_queue &&
    !target_dataslot_write_48_queue && !target_dataslot_getfile_queue &&
    !target_dataslot_openfile_queue && !command_valid;
'''

def derive(text):
    # Exact anchor checks fail closed when the inherited interface changes.
    for anchor in ('module core_bridge_cmd (', 'input wire supervisor_reset_n,',
                   'wire [197:0] bridge_command;', 'endmodule'):
        if text.count(anchor) != 1:
            raise ValueError('Diagnostic bridge source anchor changed: ' + anchor)
    text = text.replace('module core_bridge_cmd (',
                        'module companion_core_bridge_cmd (\n' + PORTS, 1)
    return text.replace('endmodule', ASSIGNS + '\nendmodule', 1)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Refusing to overwrite an existing diagnostic output')
    result = derive(args.source.read_text())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(result)

if __name__ == '__main__':
    main()
