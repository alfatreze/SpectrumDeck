#!/usr/bin/env python3
"""Isolated combinational block-I/O sum experiment; never edits production RTL."""
FUNCTION = '''
    -- Prebias the input byte, keeping register-mux data out of two serial adds.
    -- Correct the carry when the original eight-bit increment/decrement wraps.
    function sd_block_io_sum(reg_byte, input_byte : std_logic_vector(7 downto 0);
                             decrement : std_logic) return std_logic_vector is
        variable input_plus, input_minus, sum_plus, sum_minus : std_logic_vector(8 downto 0);
    begin
        input_plus := ('0' & input_byte) + 1;
        input_minus := ('0' & input_byte) - 1;
        sum_plus := ('0' & reg_byte) + input_plus;
        sum_minus := ('0' & reg_byte) + input_minus;
        if reg_byte = x"ff" then sum_plus(8) := not sum_plus(8); end if;
        if reg_byte = x"00" then sum_minus(8) := not sum_minus(8); end if;
        if decrement = '1' then return sum_minus; else return sum_plus; end if;
    end function;
'''
OLD = "ioq := ('0' & DI_Reg) + ('0' & std_logic_vector(ID16(7 downto 0)));"
NEW = 'ioq := sd_block_io_sum(RegBusA(7 downto 0), DI_Reg, IncDec_16(3));'

def transform(text):
    if text.count(OLD) != 1 or text.count('\nbegin\n') != 1:
        raise RuntimeError('CPU source scope changed')
    return text.replace('\nbegin\n', FUNCTION+'\nbegin\n').replace(OLD, NEW)
