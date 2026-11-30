#!/usr/bin/env python3
"""Bound direct one-hot ID16 priority depth: first five cases parallel, last two serial."""
from prepare_t80_bank_reused_onehot_shared import cpu_transform as shared_transform

def cpu_transform(text):
    text = shared_transform(text)
    start = text.index("    sd_read_take1 <= sd_read_cond1;")
    end = text.index("    sd_reg_read_select(0) <=", start)
    assigns = ["    sd_read_take1 <= sd_read_cond1;"]
    for i in range(2, 6):
        suppressed = " or ".join(f"sd_read_cond{j}" for j in range(1, i))
        assigns.append(f"    sd_read_take{i} <= (not ({suppressed})) and sd_read_cond{i};")
    suppressed = " or ".join(f"sd_read_cond{j}" for j in range(1, 6))
    assigns.append(f"    sd_read_skip5 <= not ({suppressed});")
    for i in range(6, 8):
        assigns.append(f"    sd_read_take{i} <= sd_read_skip{i-1} and sd_read_cond{i};")
        assigns.append(f"    sd_read_skip{i} <= sd_read_skip{i-1} and not sd_read_cond{i};")
    assigns.append("    sd_read_take8 <= sd_read_skip7;")
    return text[:start] + "\n".join(assigns) + "\n" + text[end:]
