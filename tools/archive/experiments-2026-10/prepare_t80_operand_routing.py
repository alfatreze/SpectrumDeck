#!/usr/bin/env python3
"""Isolated block operand routing and terminal comparison over the original CPU.

Keep all sequential statements, capture predicates, priorities and other ID16
consumers. No timing exceptions or extra register stages.
"""
DECL='''
    signal sd_block_addr : std_logic_vector(2 downto 0);
    signal sd_block_word : std_logic_vector(15 downto 0);
    signal sd_block_id16 : signed(15 downto 0);
'''
LOGIC='''
    -- Only consumed at the existing block-I/O flag capture predicate.
    sd_block_addr <= RegAddrA_r when IR(0)='0' else
                     Alternate & "10" when XY_State="00" else XY_State(1) & "11";
    sd_block_word <= DOR(to_integer(unsigned(sd_block_addr))*16+15 downto to_integer(unsigned(sd_block_addr))*16);
    sd_block_id16 <= signed(sd_block_word)-1 when IR(3)='1' else signed(sd_block_word)+1;
'''
def transform(text):
    anchor="ioq := ('0' & DI_Reg) + ('0' & std_logic_vector(ID16(7 downto 0)));"
    assert text.count(anchor)==1 and text.count('if ID16 = 0 then')==1 and text.count('\nbegin\n')==1
    text=text.replace(anchor,"ioq := ('0' & DI_Reg) + ('0' & std_logic_vector(sd_block_id16(7 downto 0)));")
    text=text.replace('if ID16 = 0 then', '''if (IncDec_16(3)='1' and RegBusA=x"0001") or
                       (IncDec_16(3)/='1' and RegBusA=x"ffff") then''')
    return text.replace('\nbegin\n',DECL+'\nbegin\n'+LOGIC)
