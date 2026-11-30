#!/usr/bin/env python3
"""Original decomposition of a 16-bit base plus signed eight-bit displacement.

Experimental source transformation only; preserve all inherited CPU headers.
No register, clock, reset, timing exception or assignment priority change.
"""
FUNCTION = '''
    -- SpectrumDeck: keep displacement carry out of the upper-byte adder.
    function sd_add_disp(base : std_logic_vector(15 downto 0);
                         displacement : std_logic_vector(7 downto 0)) return std_logic_vector is
        variable low_sum : unsigned(8 downto 0);
        variable high_base, high_plus, high_minus, high_result : std_logic_vector(7 downto 0);
    begin
        low_sum := ('0' & unsigned(base(7 downto 0))) + ('0' & unsigned(displacement));
        high_base := base(15 downto 8);
        high_plus := std_logic_vector(unsigned(high_base) + 1);
        high_minus := std_logic_vector(unsigned(high_base) - 1);
        high_result := high_base;
        if displacement(7) = '0' and low_sum(8) = '1' then
            high_result := high_plus;
        elsif displacement(7) = '1' and low_sum(8) = '0' then
            high_result := high_minus;
        end if;
        return high_result & std_logic_vector(low_sum(7 downto 0));
    end function;
'''

# Experimental low-byte carry-select variant. Both upper-nibble sums are
# independent of the lower-nibble carry; no extra sequential stage.
NIBBLE_FUNCTION = FUNCTION.replace(
    'variable low_sum : unsigned(8 downto 0);',
    'variable low_sum : unsigned(8 downto 0);\n        variable nibble_low, nibble_high0, nibble_high1 : unsigned(4 downto 0);'
).replace(
    "low_sum := ('0' & unsigned(base(7 downto 0))) + ('0' & unsigned(displacement));",
    """nibble_low := ('0' & unsigned(base(3 downto 0))) + ('0' & unsigned(displacement(3 downto 0)));
        nibble_high0 := ('0' & unsigned(base(7 downto 4))) + ('0' & unsigned(displacement(7 downto 4)));
        nibble_high1 := nibble_high0 + 1;
        if nibble_low(4) = '1' then
            low_sum := nibble_high1 & nibble_low(3 downto 0);
        else
            low_sum := nibble_high0 & nibble_low(3 downto 0);
        end if;"""
)

def transform(text, *, nibble_carry=False, pc_low9=False):
    import re
    if pc_low9 and not nibble_carry:raise RuntimeError("Separate PC helper requires nibble WZ experiment")
    replacements = {
        'PC <= unsigned(signed(PC) + signed(DI_Reg));': 'PC <= unsigned(sd_add_disp(std_logic_vector(PC), DI_Reg));',
        'WZ <= std_logic_vector(signed(PC) + signed(DI_Reg));': 'WZ <= sd_add_disp(std_logic_vector(PC), DI_Reg);',
        'WZ <= std_logic_vector(signed(RegBusC) + signed(DI_Reg));': 'WZ <= sd_add_disp(RegBusC, DI_Reg);',
    }
    for old,new in replacements.items():
        if text.count(old)!=1:raise RuntimeError('Changed displacement assignment scope: '+old)
        text=text.replace(old,new)
    if text.count('\nbegin\n')!=1:raise RuntimeError('Changed CPU architecture scope')
    functions=NIBBLE_FUNCTION if nibble_carry else FUNCTION
    if pc_low9:
        text=text.replace('PC <= unsigned(sd_add_disp(std_logic_vector(PC), DI_Reg));','PC <= unsigned(sd_add_disp_pc(std_logic_vector(PC), DI_Reg));')
        functions+=FUNCTION.replace('function sd_add_disp(', 'function sd_add_disp_pc(')
    text=text.replace('\nbegin\n',functions+'\nbegin\n')
    return re.sub(r'\bT80\b','T80_wz_adder',text)
