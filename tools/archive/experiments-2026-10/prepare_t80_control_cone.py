#!/usr/bin/env python3
"""Combinational ID16 prefix toggles after qualified operand-routing repair.

For binary inputs bit i toggles iff all lower bits are 1 (increment) or
0 (decrement). Keep the existing captures and consumer priorities unchanged.
"""
from prepare_t80_operand_routing import transform as routing_transform
OLD="""\tID16 <= signed(RegBusA) - 1 when IncDec_16(3) = '1' else
\t\t\tsigned(RegBusA) + 1;"""
NEW="""    ID16(0) <= not RegBusA(0);
    sd_id16_prefix: for i in 1 to 15 generate
        ID16(i) <= not RegBusA(i) when
            (IncDec_16(3)='1' and unsigned(RegBusA(i-1 downto 0))=0) or
            (IncDec_16(3)/='1' and unsigned(RegBusA(i-1 downto 0))=2**i-1)
            else RegBusA(i);
    end generate;
"""
def transform(text):
    text=routing_transform(text)
    assert text.count(OLD)==1
    return text.replace(OLD,NEW)
