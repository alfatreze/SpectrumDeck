#!/usr/bin/env python3
"""R4 R2-derived per-bank ID16 with equivalent binary bank selection."""
import re
from prepare_t80_joint_r2_bank import reg_transform as r2_reg_transform, pack_transform as r2_pack_transform, cpu_transform as r2_cpu_transform

READ_PORT = "\t\tIDReadSelect : in std_logic_vector(7 downto 0);\n"
VALUE_PORT = "\t\tID16Value : out std_logic_vector(15 downto 0);\n"

def reg_transform(text):
    text = r2_reg_transform(text)
    assert text.count(READ_PORT) == 1
    text = text.replace(READ_PORT, "", 1)
    for kind in ["Inc", "Dec"]:
        text, count = re.subn(rf"^\s*ID16{kind}\(\d+\) <= .*IDReadSelect.*;\s*$", "", text, count=16, flags=re.M)
        assert count == 16, (kind, count)
    anchor = "\n\tDOAH <= RegsH(to_integer(unsigned(AddrA)));"
    assert text.count(anchor) == 1
    decl = "\n signal ID16ReadAddr : std_logic_vector(2 downto 0);\n"
    assert text.count("\nbegin\n") == 1
    text = text.replace("\nbegin\n", decl + "\nbegin\n", 1)
    selects = ("\n    ID16ReadAddr <= \"000\" when AddrA=\"111\" else AddrA;"
               "\n    ID16Inc <= bank_inc(to_integer(unsigned(ID16ReadAddr)));"
               "\n    ID16Dec <= bank_dec(to_integer(unsigned(ID16ReadAddr)));\n")
    text = text.replace(anchor, selects + anchor, 1)
    return re.sub(r"\bT80_Reg\b", "T80_Reg_WB", text)

def pack_transform(text):
    text = r2_pack_transform(text)
    assert text.count(READ_PORT) == 1
    text = text.replace(READ_PORT, "", 1)
    return re.sub(r"\bT80_Reg\b", "T80_Reg_WB", text)

def cpu_transform(text):
    text = r2_cpu_transform(text)
    start = text.index("    function sd_addr_onehot(")
    end = text.index("\nbegin\n", start)
    # The R4 register bank uses the already-resolved RegAddrA directly.
    text = text[:start] + "    signal sd_id16_select : std_logic;\n" + text[end:]
    text = text.replace("\tsd_reg_read_select <= sd_addr_onehot(RegAddrA);\n", "")
    text = text.replace("\t\t\tIDReadSelect => sd_reg_read_select,\n", "")
    assert "sd_reg_read_select" not in text and "IDReadSelect =>" not in text
    return text
