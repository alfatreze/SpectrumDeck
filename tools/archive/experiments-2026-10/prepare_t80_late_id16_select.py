#!/usr/bin/env python3
"""Compute each register's ID16 before the late register selection; no new state."""
from prepare_t80_control_cone import transform as prior_transform, NEW as PRIOR
DECL='''
    signal sd_id16_words : std_logic_vector(127 downto 0);
    attribute keep : boolean;
    attribute keep of sd_id16_words : signal is true;
'''
NEW='''    sd_id16_registers: for r in 0 to 7 generate
        sd_id16_words(r*16) <= not DOR(r*16);
        sd_id16_bits: for b in 1 to 15 generate
            sd_id16_words(r*16+b) <= not DOR(r*16+b) when
                (IncDec_16(3)='1' and unsigned(DOR(r*16+b-1 downto r*16))=0) or
                (IncDec_16(3)/='1' and unsigned(DOR(r*16+b-1 downto r*16))=2**b-1)
                else DOR(r*16+b);
        end generate;
    end generate;
    ID16 <= signed(sd_id16_words(to_integer(unsigned(RegAddrA))*16+15 downto to_integer(unsigned(RegAddrA))*16));
'''
def transform(text):
    text=prior_transform(text)
    assert text.count(PRIOR)==1 and text.count('\nbegin\n')==1 and 'attribute keep :' not in text
    return text.replace(PRIOR,NEW).replace('\nbegin\n',DECL+'\nbegin\n')
