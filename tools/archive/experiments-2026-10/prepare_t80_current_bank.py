#!/usr/bin/env python3
"""Rebase the per-bank ID16 experiment on the current T80 source.

This is an isolated diagnostic transform. It preserves the current RegAddrA
priority and only changes the source of ID16 arithmetic/writeback.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_t80_register_writeback import reg_transform as base_reg_transform
from prepare_t80_register_writeback import pack_transform as base_pack_transform

PORTS = "\t\tIDSelect : in std_logic := '0';\n\t\tIDDown : in std_logic := '0';\n"
READ_PORT = "\t\tIDReadSelect : in std_logic_vector(7 downto 0);\n"
VALUE_PORT = "\t\tID16Value : out std_logic_vector(15 downto 0);\n"


def reg_transform(text):
    text = base_reg_transform(text)
    iddown = "\t\tIDDown : in std_logic := '0';"
    assert text.count(iddown) == 1 and VALUE_PORT not in text
    text = text.replace(iddown, iddown + "\n" + READ_PORT + VALUE_PORT, 1)
    declaration = "\n signal ID16Inc, ID16Dec : std_logic_vector(15 downto 0);\n"
    assert text.count("\nbegin\n") == 1
    text = text.replace("\nbegin\n", declaration + "\nbegin\n", 1)
    anchor = "\tDOAH <= RegsH(to_integer(unsigned(AddrA)));"
    assert text.count(anchor) == 1
    reductions = []
    for bit in range(16):
        reductions.append(
            f"    ID16Inc({bit}) <= " + " or ".join(
                f"(bank_inc({bank})({bit}) and IDReadSelect({bank}))" for bank in range(8)
            ) + ";"
        )
        reductions.append(
            f"    ID16Dec({bit}) <= " + " or ".join(
                f"(bank_dec({bank})({bit}) and IDReadSelect({bank}))" for bank in range(8)
            ) + ";"
        )
    reductions.append("    ID16Value <= ID16Inc when IDDown/='1' else ID16Dec;")
    return text.replace(anchor, "\n" + "\n".join(reductions) + "\n" + anchor, 1)


def pack_transform(text):
    text = base_pack_transform(text)
    iddown = "\t\tIDDown : in std_logic := '0';"
    assert text.count(iddown) == 1 and READ_PORT not in text
    return text.replace(iddown, iddown + "\n" + READ_PORT + VALUE_PORT, 1)


def cpu_transform(text):
    old = "\tID16 <= signed(RegBusA) - 1 when IncDec_16(3) = '1' else\n\t\t\tsigned(RegBusA) + 1;"
    assert text.count(old) == 1, "current T80 ID16 expression changed"
    assert text.count("\tRegs : T80_Reg") == 1, "expected one current register-file instance"
    assert "signal RegID16" not in text
    text = text.replace(old, "\tID16 <= signed(RegID16);")
    text = text.replace(
        "\tsignal RegBusC              : std_logic_vector(15 downto 0);",
        "\tsignal RegBusC              : std_logic_vector(15 downto 0);\n"
        "\tsignal RegID16             : std_logic_vector(15 downto 0);",
        1,
    )
    pred = "IncDec_16(2) = '1' and ((TState = 2 and MCycle /= \"001\") or (TState = 3 and MCycle = \"001\"))"
    insert = """
    function sd_addr_onehot(a : std_logic_vector(2 downto 0)) return std_logic_vector is
        variable r : std_logic_vector(7 downto 0) := (others => '0');
    begin
        case a is
            when "000" => r(0):='1'; when "001" => r(1):='1';
            when "010" => r(2):='1'; when "011" => r(3):='1';
            when "100" => r(4):='1'; when "101" => r(5):='1';
            when "110" => r(6):='1'; when others => r(7):='1';
        end case;
        return r;
    end function;
    signal sd_reg_read_select : std_logic_vector(7 downto 0);
"""
    assert text.count("\nbegin\n") == 1
    text = text.replace("\nbegin\n", "\n" + insert + "\nbegin\n", 1)
    # Keep these alternatives byte-for-byte equivalent to RegAddrA's priority.
    anchor = "\tRegAddrB <="
    assert text.count(anchor) == 1
    select_logic = f'''
    sd_reg_read_select <=
        sd_addr_onehot(Alternate & IncDec_16(1 downto 0)) when (TState = 2 or
            (TState = 3 and MCycle = "001" and IncDec_16(2) = '1')) and XY_State = "00" else
        sd_addr_onehot(XY_State(1) & "11") when (TState = 2 or
            (TState = 3 and MCycle = "001" and IncDec_16(2) = '1')) and IncDec_16(1 downto 0) = "10" else
        sd_addr_onehot(Alternate & "10") when ExchangeDH = '1' and TState = 3 else
        sd_addr_onehot(Alternate & "01") when (ExchangeDH = '1' or I_MULU = '1') and TState = 4 else
        sd_addr_onehot(Alternate & "10") when ExchangeWH = '1' and XY_State = "00" and TState = 4 else
        sd_addr_onehot(XY_State(1) & "11") when ExchangeWH = '1' and TState = 4 else
        sd_addr_onehot("010") when LDHLSP = '1' and TState = 4 else
        sd_addr_onehot(RegAddrA_r);
    sd_id16_select <= '1' when {pred} else '0';
'''
    # Add the dedicated ID16 selector signal to the declarations.
    text = text.replace(
        "    signal sd_reg_read_select : std_logic_vector(7 downto 0);",
        "    signal sd_reg_read_select : std_logic_vector(7 downto 0);\n"
        "    signal sd_id16_select : std_logic;",
        1,
    )
    text = text.replace(anchor, select_logic + "\n" + anchor, 1)
    port_anchor = "\t\t\tClk => CLK_n,"
    assert text.count(port_anchor) == 1
    text = text.replace(
        port_anchor,
        "\t\t\tIDSelect => sd_id16_select,\n"
        "\t\t\tIDDown => IncDec_16(3),\n"
        "\t\t\tIDReadSelect => sd_reg_read_select,\n"
        "\t\t\tID16Value => RegID16,\n" + port_anchor,
        1,
    )
    text = text.replace("\tRegs : T80_Reg", "\tRegs : entity work.T80_Reg", 1)
    return text
