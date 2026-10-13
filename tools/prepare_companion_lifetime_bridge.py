#!/usr/bin/env python3
"""Explicit diagnostic-only APF reset/transport lifetime separation.

Exports unchanged command observations plus a parent-supplied cold-lifetime
reset for transfer mailboxes/FSM. APF reset_n still reports Reset Enter/Exit.
Production source and the previous port-only derivative remain unchanged.
"""
import argparse
from pathlib import Path
from prepare_companion_bridge import derive
def lifetime_bridge(text):
 text=derive(text)
 changes={'module companion_core_bridge_cmd (':'module companion_lifetime_bridge_cmd (\ninput wire diagnostic_lifetime_reset_n,',
  '.async_reset_n(reset_n), .reset_n(bridge_reset_n)':'.async_reset_n(diagnostic_lifetime_reset_n), .reset_n(bridge_reset_n)'}
 for old,new in changes.items():
  if text.count(old)!=1:raise ValueError('Lifetime bridge anchor drift: '+old)
  text=text.replace(old,new)
 return text
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--source',required=True,type=Path);p.add_argument('--output',required=True,type=Path);args=p.parse_args()
 if args.output.exists():p.error('Preserve existing derivative; choose a new output')
 args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(lifetime_bridge(args.source.read_text()))
