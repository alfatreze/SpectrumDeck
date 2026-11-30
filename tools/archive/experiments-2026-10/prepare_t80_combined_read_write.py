#!/usr/bin/env python3
"""Combine qualified bank-local writes and per-word preselected read arithmetic.

The rejected parents remain unchanged. This is a new whole-consumer experiment,
not an arithmetic-only retry. All existing captures and control priorities stay.
"""
from prepare_t80_register_writeback import cpu_transform as write_cpu, reg_transform, pack_transform
from prepare_t80_control_cone import NEW as OLD_READ
from prepare_t80_late_id16_select import DECL, NEW as READ_LOGIC

def cpu_transform(text):
 text=write_cpu(text)
 assert text.count(OLD_READ)==1 and text.count('\nbegin\n')==1 and 'attribute keep :' not in text
 return text.replace(OLD_READ,READ_LOGIC).replace('\nbegin\n',DECL+'\nbegin\n',1)
