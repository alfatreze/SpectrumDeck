#!/usr/bin/env python3
"""Apply the current per-bank ID16 experiment to the measured joint-r2 CPU.

This keeps R2's InstructionBus, WZ, block-I/O and other CPU repairs intact.
The selector is derived from the actual resolved RegAddrA so its priority is
shared with the register-file read port. No state or capture edge is added.
"""
from prepare_t80_register_writeback import reg_transform as _reg_transform
from prepare_t80_register_writeback import pack_transform as _pack_transform

READ_PORT = "\t\tIDReadSelect : in std_logic_vector(7 downto 0);\n"
VALUE_PORT = "\t\tID16Value : out std_logic_vector(15 downto 0);\n"


def reg_transform(text):
    text = _reg_transform(text)
    anchor = "\t\tIDDown : in std_logic := '0';"
    assert text.count(anchor) == 1 and text.count(VALUE_PORT) == 0
    text = text.replace(anchor, anchor + "\n" + READ_PORT + VALUE_PORT, 1)
    decl = "\n signal ID16Inc, ID16Dec : std_logic_vector(15 downto 0);\n"
    assert text.count("\nbegin\n") == 1
    text = text.replace("\nbegin\n", decl + "\nbegin\n", 1)
    anchor = "\tDOAH <= RegsH(to_integer(unsigned(AddrA)));"
    assert text.count(anchor) == 1
    reductions = []
    for bit in range(16):
        reductions.append("    ID16Inc(%d) <= %s;" % (bit, " or ".join(
            "(bank_inc(%d)(%d) and IDReadSelect(%d))" % (bank, bit, bank)
            for bank in range(8))))
        reductions.append("    ID16Dec(%d) <= %s;" % (bit, " or ".join(
            "(bank_dec(%d)(%d) and IDReadSelect(%d))" % (bank, bit, bank)
            for bank in range(8))))
    reductions.append("    ID16Value <= ID16Inc when IDDown/='1' else ID16Dec;")
    return text.replace(anchor, "\n" + "\n".join(reductions) + "\n" + anchor, 1)


def pack_transform(text):
    text = _pack_transform(text)
    anchor = "\t\tIDDown : in std_logic := '0';"
    assert text.count(anchor) == 1 and text.count(READ_PORT) == 0
    return text.replace(anchor, anchor + "\n" + READ_PORT + VALUE_PORT, 1)


def cpu_transform(text):
    assert text.count("    ID16(0) <= not RegBusA(0);") == 1
    start = text.index("    ID16(0) <= not RegBusA(0);")
    # Stop at the immediately following register-write-enable process. The R2
    # source has that process and TmpAddr2 between ID16 generation and Save_Mux;
    # preserve both verbatim.
    end = text.index("\n\n\tprocess (Save_ALU_r", start)
    prefix = text[start:end]
    assert prefix.count("sd_id16_prefix: for i in 1 to 15 generate") == 1
    assert "ID16 <= signed(RegID16);" not in text
    text = text[:start] + "    ID16 <= signed(RegID16);" + text[end:]

    signal_anchor = "\tsignal ID16                 : signed(15 downto 0);"
    assert text.count(signal_anchor) == 1
    text = text.replace(signal_anchor, signal_anchor +
                        "\n\tsignal RegID16              : std_logic_vector(15 downto 0);", 1)

    function_text = '''
    function sd_addr_onehot(a : std_logic_vector(2 downto 0)) return std_logic_vector is
        variable r : std_logic_vector(7 downto 0) := (others => '0');
    begin
        case a is
            when "000" => r(0):='1'; when "001" => r(1):='1';
            when "010" => r(2):='1'; when "011" => r(3):='1';
            when "100" => r(4):='1'; when "101" => r(5):='1';
            when "110" => r(6):='1'; when others => r(0):='1';
        end case;
        return r;
    end function;
    signal sd_reg_read_select : std_logic_vector(7 downto 0);
    signal sd_id16_select : std_logic;
'''
    assert text.count("\nbegin\n") == 1
    text = text.replace("\nbegin\n", "\n" + function_text + "\nbegin\n", 1)
    predicate = "IncDec_16(2) = '1' and ((TState = 2 and MCycle /= \"001\") or (TState = 3 and MCycle = \"001\"))"
    anchor = "\tRegAddrA <="
    assert text.count(anchor) == 1
    text = text.replace(anchor,
        "\tsd_reg_read_select <= sd_addr_onehot(RegAddrA);\n"
        "\tsd_id16_select <= '1' when " + predicate + " else '0';\n\n" + anchor, 1)

    instance = "\tRegs : T80_Reg\n\t\tport map("
    assert text.count(instance) == 1
    text = text.replace(instance, "\tRegs : entity work.T80_Reg\n\t\tport map(", 1)
    port_anchor = "\t\t\tClk => CLK_n,"
    assert text.count(port_anchor) == 1
    text = text.replace(port_anchor,
        "\t\t\tIDSelect => sd_id16_select,\n"
        "\t\t\tIDDown => IncDec_16(3),\n"
        "\t\t\tIDReadSelect => sd_reg_read_select,\n"
        "\t\t\tID16Value => RegID16,\n" + port_anchor, 1)
    return text
