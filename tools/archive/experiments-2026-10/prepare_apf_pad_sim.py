#!/usr/bin/env python3
"""Declaration-only PAD simulation adapter; no production APF source edits."""
import re
def adapt(text):
 original=text
 port='inout   reg             pad_1wire,'
 if text.count(port)!=1:raise ValueError('PAD port anchor drift')
 text=text.replace(port,'inout   wire            pad_1wire,')
 text=re.sub(r'\bpad_1wire(\s*<=)',r'pad_drive\1',text)
 start=text.index('    reg         reset_tr_n;');end=text.index('always @(posedge clk) begin',start)
 declarations=text[start:end];text=text[:start]+text[end:]
 anchor='// protocol fsm';insertion='reg pad_drive;\nassign pad_1wire=pad_drive;\n'+declarations
 if text.count(anchor)!=1:raise ValueError('PAD declaration anchor drift')
 text=text.replace(anchor,insertion+anchor)
 reversed_text=text.replace(insertion+anchor,anchor).replace('inout   wire            pad_1wire,',port)
 reversed_text=re.sub(r'\bpad_drive(\s*<=)',r'pad_1wire\1',reversed_text)
 tail=original[end:]
 if reversed_text.count(tail)!=1:raise ValueError('PAD inverse anchor drift')
 reversed_text=reversed_text.replace(tail,declarations+tail)
 if reversed_text!=original:raise ValueError('Unexpected PAD source delta')
 return text
