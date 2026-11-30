#!/usr/bin/env python3
"""Portable declaration-only simulation copy of APF SPI peripheral.

Icarus rejects inherited inout-reg procedural drivers and forward declarations.
Move declarations and introduce explicit tri-state drive registers. RX always
reads the resolved port wires. FSM/actions/clocking/constants remain intact.
Never used as production synthesis source; preserve APF license/header/body.
"""
import re
def adapt(text):
 original=text
 # Match original whitespace exactly and relocate the two forward declarations.
 declarations=[]
 for name in ['rx_byte','rx_byte_done']:
  pattern=r'^    reg[^;\n]*\b'+name+r';[^\n]*\n'
  matches=list(re.finditer(pattern,text,re.M))
  if len(matches)!=1:raise ValueError('Forward declaration anchor drift: '+name)
  declarations.append(matches[0].group());text=text.replace(matches[0].group(),'')
 insertion=''.join(declarations)
 for name in ['phy_spimosi','phy_spimiso','phy_spiclk']:
  pattern=r'inout   reg             '+name+','
  if text.count(pattern)!=1:raise ValueError('Inout anchor drift: '+name)
  text=text.replace(pattern,'inout   wire            '+name+',')
  text=re.sub(r'\b'+name+r'(\s*<=)',name+'_drive'+r'\1',text)
  insertion+=f'reg {name}_drive;\nassign {name}={name}_drive;\n'
 anchor='// clock domain: clk (74.25mhz) rising edge'
 if text.count(anchor)!=1:raise ValueError('Module declaration anchor drift')
 text=text.replace(anchor,insertion+anchor)
 # All changes are limited to declarations/drivers; exact inverse must match.
 reversed_text=text.replace(insertion+anchor,anchor)
 for name in ['phy_spimosi','phy_spimiso','phy_spiclk']:
  reversed_text=reversed_text.replace('inout   wire            '+name+',','inout   reg             '+name+',')
  reversed_text=re.sub(r'\b'+name+r'_drive(\s*<=)',name+r'\1',reversed_text)
 # Restore the contiguous forward-declaration block before its unchanged tail.
 block=''.join(declarations)
 if block not in original:raise ValueError('Nonconsecutive forward declarations')
 after=original[original.index(block)+len(block):]
 if reversed_text.count(after)!=1:raise ValueError('Reverse declaration anchor ambiguous')
 reversed_text=reversed_text.replace(after,block+after)
 if reversed_text!=original:raise ValueError('Unexpected SPI source delta')
 return text
