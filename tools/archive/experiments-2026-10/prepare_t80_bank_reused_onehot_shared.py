#!/usr/bin/env python3
"""Share ID16 branch predicates and priority prefixes in one-hot bank reads."""
from prepare_t80_bank_reused_onehot import cpu_transform as r7_cpu_transform

CONDITIONS = [
    "sd_read_phase = '1' and XY_State = \"00\"",
    "sd_read_phase = '1' and IncDec_16(1 downto 0) = \"10\"",
    "ExchangeDH = '1' and TState = 3",
    "(ExchangeDH = '1' or I_MULU = '1') and TState = 4",
    "ExchangeWH = '1' and XY_State = \"00\" and TState = 4",
    "ExchangeWH = '1' and TState = 4",
    "LDHLSP = '1' and TState = 4",
]

def cpu_transform(text):
    text = r7_cpu_transform(text)
    old = "\n".join(f"\t signal sd_read_take{i} : std_logic;" for i in range(1,9))
    old = "\n".join([old,
        "\t signal sd_read_phase : std_logic;",
        "\t signal sd_read_skip1, sd_read_skip2, sd_read_skip3, sd_read_skip4 : std_logic;",
        "\t signal sd_read_skip5, sd_read_skip6, sd_read_skip7 : std_logic;",
        "\t signal sd_read_cond1, sd_read_cond2, sd_read_cond3, sd_read_cond4 : std_logic;",
        "\t signal sd_read_cond5, sd_read_cond6, sd_read_cond7 : std_logic;"])
    anchor = "    signal sd_reg_read_select : std_logic_vector(7 downto 0);"
    assert text.count(anchor) == 1
    text = text.replace(anchor, anchor + "\n" + old)
    start = text.index("    sd_reg_read_select <=\n")
    end = text.index("\n\tRegAddrB <=", start)
    assigns = [
        "    sd_read_phase <= '1' when (TState = 2 or (TState = 3 and MCycle = \"001\" and IncDec_16(2) = '1')) else '0';",
    ]
    for i, condition in enumerate(CONDITIONS, 1):
        assigns.append(f"    sd_read_cond{i} <= '1' when {condition} else '0';")
    assigns += [
        "    sd_read_take1 <= sd_read_cond1;",
        "    sd_read_skip1 <= not sd_read_cond1;",
    ]
    for i in range(2, 8):
        assigns.append(f"    sd_read_take{i} <= sd_read_skip{i-1} and sd_read_cond{i};")
        assigns.append(f"    sd_read_skip{i} <= sd_read_skip{i-1} and not sd_read_cond{i};")
    assigns.append("    sd_read_take8 <= sd_read_skip7;")
    addrs = [
        lambda b: f"(Alternate = '{b>>2}' and IncDec_16(1 downto 0) = \"{b&3:02b}\")",
        lambda b: f"(XY_State(1) = '{b>>2}')" if (b&3)==3 else None,
        lambda b: f"(Alternate = '{b>>2}')" if (b&3)==2 else None,
        lambda b: f"(Alternate = '{b>>2}')" if (b&3)==1 else None,
        lambda b: f"(Alternate = '{b>>2}')" if (b&3)==2 else None,
        lambda b: f"(XY_State(1) = '{b>>2}')" if (b&3)==3 else None,
        lambda b: "true" if b==2 else None,
        lambda b: f"(RegAddrA_r = \"{b:03b}\")",
    ]
    for bank in range(8):
        terms = []
        for i, address in enumerate(addrs, 1):
            selected = address(bank)
            if selected is not None:
                terms.append(f"(sd_read_take{i} = '1' and {selected})")
        assigns.append(f"    sd_reg_read_select({bank}) <= '1' when " + " or ".join(terms) + " else '0';")
    return text[:start] + "\n".join(assigns) + text[end:]
