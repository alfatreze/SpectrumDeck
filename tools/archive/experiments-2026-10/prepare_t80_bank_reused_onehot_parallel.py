#!/usr/bin/env python3
"""Share raw ID16 conditions but form priority guards in parallel, avoiding a serial skip chain."""
from prepare_t80_bank_reused_onehot_shared import cpu_transform as shared_transform


def cpu_transform(text):
    text = shared_transform(text)
    start = text.index("    sd_read_take1 <= sd_read_cond1;")
    end = text.index("    sd_reg_read_select(0) <=", start)
    assigns = ["    sd_read_take1 <= sd_read_cond1;"]
    for i in range(2, 8):
        suppressed = " or ".join(f"sd_read_cond{j}" for j in range(1, i))
        assigns.append(f"    sd_read_take{i} <= (not ({suppressed})) and sd_read_cond{i};")
    suppressed = " or ".join(f"sd_read_cond{j}" for j in range(1, 8))
    assigns.append(f"    sd_read_take8 <= not ({suppressed});")
    # Remove serial skip declarations/assignments inherited from r9. Conditions
    # and ordered selectors remain binary equivalent, with no cumulative depth.
    lines = text.splitlines()
    lines = [line for line in lines if "sd_read_skip" not in line]
    text = "\n".join(lines) + "\n"
    start = text.index("    sd_read_take1 <= sd_read_cond1;")
    end = text.index("    sd_reg_read_select(0) <=", start)
    return text[:start] + "\n".join(assigns) + "\n" + text[end:]
