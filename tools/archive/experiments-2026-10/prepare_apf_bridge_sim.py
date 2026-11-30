#!/usr/bin/env python3
"""Reversible net/driver declarations for original bidirectional APF SPI RTL."""
import re
def adapt(original):
 text=original;declarations=[]
 for name in ['phy_spiclk','phy_spimosi','phy_spimiso']:
  old='inout   reg             '+name+',';new='inout   wire            '+name+','
  assert text.count(old)==1,name;text=text.replace(old,new)
  text=re.sub(r'\b'+name+r'(\s*<=)',name+'_drive'+r'\1',text)
  declarations.append('reg '+name+'_drive;\nassign '+name+'='+name+'_drive;\n')
 start=text.index('    reg [1:0]   rx_latch_idx;');end=text.index('always @(posedge phy_spiclk or posedge phy_spiss) begin',start)
 receiver_declarations=text[start:end];text=text[:start]+text[end:]
 insertion=''.join(declarations)+receiver_declarations;anchor='// clock domain: clk (74.25mhz) rising edge'
 assert text.count(anchor)==1;text=text.replace(anchor,insertion+anchor)
 reverse=text.replace(insertion+anchor,anchor)
 receiver_anchor='always @(posedge phy_spiclk or posedge phy_spiss) begin'
 assert reverse.count(receiver_anchor)==1
 reverse=reverse.replace(receiver_anchor,receiver_declarations+receiver_anchor)
 for name in ['phy_spiclk','phy_spimosi','phy_spimiso']:
  reverse=reverse.replace('inout   wire            '+name+',','inout   reg             '+name+',')
  reverse=re.sub(r'\b'+name+r'_drive(\s*<=)',name+r'\1',reverse)
 assert reverse==original,'Unexpected APF SPI logic delta'
 return text
