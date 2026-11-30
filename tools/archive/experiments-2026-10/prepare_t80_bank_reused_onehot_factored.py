#!/usr/bin/env python3
"""Factor prioritized ID16 bank selection into shared take predicates + SOP."""
from prepare_t80_bank_reused_onehot import cpu_transform as r7_cpu_transform


def cpu_transform(text):
    text = r7_cpu_transform(text)
    conditions = [
        "((TState = 2 or (TState = 3 and MCycle = \"001\" and IncDec_16(2) = '1')) and XY_State = \"00\")",
        "((TState = 2 or (TState = 3 and MCycle = \"001\" and IncDec_16(2) = '1')) and IncDec_16(1 downto 0) = \"10\")",
        "(ExchangeDH = '1' and TState = 3)",
        "((ExchangeDH = '1' or I_MULU = '1') and TState = 4)",
        "(ExchangeWH = '1' and XY_State = \"00\" and TState = 4)",
        "(ExchangeWH = '1' and TState = 4)",
        "(LDHLSP = '1' and TState = 4)",
    ]
    old="\n".join(f"\t signal sd_read_take{i} : std_logic;" for i in range(1,9))
    # Add shared mutually-exclusive branch enables beside the existing selector.
    anchor="    signal sd_reg_read_select : std_logic_vector(7 downto 0);"
    assert text.count(anchor)==1
    text=text.replace(anchor, anchor+"\n"+old)
    start = text.index("    sd_reg_read_select <=\n")
    end = text.index("\n\tRegAddrB <=", start)
    assigns=[]
    for i,c in enumerate(conditions,1):
        earlier=' and '.join(f"not ({x})" for x in conditions[:i-1])
        expr=c if not earlier else f"({earlier}) and ({c})"
        assigns.append(f"    sd_read_take{i} <= '1' when {expr} else '0';")
    earlier=' and '.join(f"not ({x})" for x in conditions)
    assigns.append(f"    sd_read_take8 <= '1' when {earlier} else '0';")
    addrs=[
        lambda b: f"(Alternate = '{b>>2}' and IncDec_16(1 downto 0) = \"{b&3:02b}\")",
        lambda b: f"(XY_State(1) = '{b>>2}')" if (b&3)==3 else "false",
        lambda b: f"(Alternate = '{b>>2}')" if (b&3)==2 else "false",
        lambda b: f"(Alternate = '{b>>2}')" if (b&3)==1 else "false",
        lambda b: f"(Alternate = '{b>>2}')" if (b&3)==2 else "false",
        lambda b: f"(XY_State(1) = '{b>>2}')" if (b&3)==3 else "false",
        lambda b: "true" if b==2 else "false",
        lambda b: f"(RegAddrA_r = \"{b:03b}\")",
    ]
    for b in range(8):
        terms=[]
        for i,addr in enumerate(addrs,1):
            a=addr(b)
            if a!='false': terms.append(f"(sd_read_take{i} = '1' and {a})")
        assigns.append(f"    sd_reg_read_select({b}) <= '1' when "+' or '.join(terms)+" else '0';")
    text=text[:start]+"\n".join(assigns)+text[end:]
    return text
