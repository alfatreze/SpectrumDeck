#!/usr/bin/env python3
"""Isolated per-bank increment/decrement writeback; no added state or latency.

Input must be the qualified joint-r2 CPU, not the rejected select-r3 variant.
Keep restore precedence and existing byte/clock enables. Binary-input identity.
"""
from pathlib import Path
import argparse
PORTS="\t\tIDSelect : in std_logic := '0';\n\t\tIDDown : in std_logic := '0';\n"
OVERRIDE='''\t\tif IncDec_16(2) = '1' and ((TState = 2 and MCycle /= "001") or (TState = 3 and MCycle = "001")) then
\t\t\tRegDIH <= std_logic_vector(ID16(15 downto 8));
\t\t\tRegDIL <= std_logic_vector(ID16(7 downto 0));
\t\tend if;
'''
PREDICATE="IncDec_16(2) = '1' and ((TState = 2 and MCycle /= \"001\") or (TState = 3 and MCycle = \"001\"))"
def cpu_transform(text):
    assert text.count(OVERRIDE)==1 and text.count('Regs : T80_Reg')==1
    assert 'sd_id16_words' not in text and 'sd_id16_prefix:' in text
    text=text.replace(OVERRIDE,'')
    text=text.replace('\nbegin\n',"\n signal sd_register_id_select : std_logic;\nbegin\n sd_register_id_select <= '1' when "+PREDICATE+" else '0';\n",1)
    text=text.replace('Regs : T80_Reg','Regs : entity work.T80_Reg')
    text=text.replace('Clk => CLK_n,',"IDSelect => sd_register_id_select,\n            IDDown => IncDec_16(3),\n            Clk => CLK_n,",1)
    return text

def reg_transform(text):
    assert text.count('entity T80_Reg is')==1 and 'IDSelect' not in text
    text=text.replace('\t\tClk     :',PORTS+'\t\tClk     :',1)
    decl='''
 type word_image is array(0 to 7) of std_logic_vector(15 downto 0);
 signal bank_inc, bank_dec : word_image;
 signal inc_hi, dec_hi, base_hi, inc_lo, dec_lo, base_lo : std_logic_vector(7 downto 0);
 attribute keep : boolean;
 attribute keep of bank_inc, bank_dec, inc_hi, dec_hi, base_hi, inc_lo, dec_lo, base_lo : signal is true;
'''
    text=text.replace('\nbegin\n',decl+'\nbegin\n',1)
    start=text.index('\tprocess (Clk)');end=text.index('\n\tDOAH <=',start)
    logic=''' bank_writes: for r in 0 to 7 generate
   bank_inc(r)(0) <= not RegsL(r)(0);
   bank_dec(r)(0) <= not RegsL(r)(0);
   prefix_bits: for b in 1 to 15 generate
     bank_inc(r)(b) <= not (RegsH(r) & RegsL(r))(b) when
       unsigned((RegsH(r) & RegsL(r))(b-1 downto 0))=2**b-1 else (RegsH(r) & RegsL(r))(b);
     bank_dec(r)(b) <= not (RegsH(r) & RegsL(r))(b) when
       unsigned((RegsH(r) & RegsL(r))(b-1 downto 0))=0 else (RegsH(r) & RegsL(r))(b);
   end generate;
'''
    # VHDL cannot slice a concatenation directly: use a named local wire.
    logic=logic.replace('generate\n   bank_inc','generate\n   signal word_now : std_logic_vector(15 downto 0);\n begin\n   word_now <= RegsH(r) & RegsL(r);\n   bank_inc',1).replace('(RegsH(r) & RegsL(r))','word_now')
    for side,we in [('hi','WEH'),('lo','WEL')]:
      for mode,cond in [('inc',"IDSelect='1' and IDDown/='1'"),('dec',"IDSelect='1' and IDDown='1'"),('base',"IDSelect/='1'")]:
        logic+=f"   {mode}_{side}(r) <= '1' when CEN='1' and {we}='1' and unsigned(AddrA)=r and {cond} else '0';\n"
    logic+='''   process(Clk)
   begin
     if rising_edge(Clk) then
       if DIRSet='1' then
         RegsH(r) <= DIR(r*16+15 downto r*16+8);
         RegsL(r) <= DIR(r*16+7 downto r*16);
       else
         if inc_hi(r)='1' then RegsH(r)<=bank_inc(r)(15 downto 8);
         elsif dec_hi(r)='1' then RegsH(r)<=bank_dec(r)(15 downto 8);
         elsif base_hi(r)='1' then RegsH(r)<=DIH; end if;
         if inc_lo(r)='1' then RegsL(r)<=bank_inc(r)(7 downto 0);
         elsif dec_lo(r)='1' then RegsL(r)<=bank_dec(r)(7 downto 0);
         elsif base_lo(r)='1' then RegsL(r)<=DIL; end if;
       end if;
     end if;
   end process;
 end generate;
'''
    return text[:start]+logic+text[end:]
def pack_transform(text):
    start=text.index('\tcomponent T80_Reg');end=text.index('\tend component;',start)
    part=text[start:end];assert part.count('port(')==1
    return text[:start]+part.replace('port(','port(\n'+PORTS,1)+text[end:]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--baseline',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 a.output.mkdir(parents=True,exist_ok=False)
 for name,fn in [('T80.vhd',cpu_transform),('T80_Reg.vhd',reg_transform),('T80_Pack.vhd',pack_transform)]:
  (a.output/name).write_text(fn((a.baseline/name).read_text()))
if __name__=='__main__':main()
