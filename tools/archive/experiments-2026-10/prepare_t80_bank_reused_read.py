#!/usr/bin/env python3
"""Use T80_Reg's existing per-bank increment/decrement results for ID16 reads."""
from prepare_t80_register_writeback import cpu_transform as write_cpu, reg_transform as write_reg, pack_transform as write_pack
from prepare_t80_control_cone import NEW as OLD_READ

REG_ID_PORT = "\t\tIDDown : in std_logic := '0';"
REG_ID_OUTPUT = "\t\tID16Value : out std_logic_vector(15 downto 0);"
REG_ID_ASSIGN = "\tID16Value <= bank_inc(to_integer(unsigned(AddrA))) when IDDown/='1' else bank_dec(to_integer(unsigned(AddrA)));"

def reg_transform(text):
    text = write_reg(text)
    assert text.count(REG_ID_PORT) == 1
    text = text.replace(REG_ID_PORT, REG_ID_PORT + "\n" + REG_ID_OUTPUT)
    anchor = "\n\tDOAH <= RegsH(to_integer(unsigned(AddrA)));"
    assert text.count(anchor) == 1
    return text.replace(anchor, "\n" + REG_ID_ASSIGN + anchor)

def pack_transform(text):
    text = write_pack(text)
    assert text.count(REG_ID_PORT) == 1
    return text.replace(REG_ID_PORT, REG_ID_PORT + "\n" + REG_ID_OUTPUT)

def cpu_transform(text):
    text = write_cpu(text)
    assert text.count(OLD_READ) == 1
    text = text.replace(OLD_READ, "    ID16 <= signed(RegID16);")
    dor = "\tsignal DOR                  : std_logic_vector(127 downto 0);"
    assert text.count(dor) == 1
    text = text.replace(dor, dor + "\n\tsignal RegID16              : std_logic_vector(15 downto 0);")
    port = "IDDown => IncDec_16(3),"
    assert text.count(port) == 1
    text = text.replace(port, port + "\n\t\t\tID16Value => RegID16,")
    return text
