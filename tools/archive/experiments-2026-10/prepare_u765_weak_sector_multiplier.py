#!/usr/bin/env python3
"""Encode the remaining EDSK weak-sector multiplier as a small decrementing state."""
import re


def transform(text):
    # Input is the already-proved r12 FDC control rewrite; do not reapply it.
    assert text.count("reg i_timeout_done, i_sector_live, i_weak_multiple;") == 1
    text = text.replace("reg i_timeout_done, i_sector_live, i_weak_multiple;",
                        "reg i_timeout_done, i_sector_live;\n    reg [2:0] i_weak_multiplier;")
    assert text.count("reg [16:0] i_bytes_three;") == 1
    text = text.replace("reg [16:0] i_bytes_three;", "")
    declaration = "function automatic [15:0] sd_requested_bytes(input [7:0] size_code, dtl);"
    assert text.count(declaration) == 1
    function = '''function automatic [2:0] sd_weak_multiplier(input [15:0] sector, input [15:0] bytes);
    reg [16:0] triple;
    begin
        triple = {bytes,1'b0} + {1'b0,bytes};
        if ({2'b0,sector} == {bytes,2'b00})
            sd_weak_multiplier = 3'd4;
        else if ({1'b0,sector} == triple)
            sd_weak_multiplier = 3'd3;
        else if ({1'b0,sector} == {bytes,1'b0})
            sd_weak_multiplier = 3'd2;
        else
            sd_weak_multiplier = 3'd0;
    end
endfunction
'''
    text = text.replace(declaration, function + declaration)
    old = "i_weak_sector <= 0;"
    assert text.count(old) == 1
    text = text.replace(old, old + "\n\t\t\t\t\ti_weak_multiplier <= sd_weak_multiplier(i_sector_size, sd_requested_bytes(i_n, i_dtl));")
    old_load = "i_weak_multiple <= sd_weak_multiple(i_sector_size, sd_requested_bytes(i_n, i_dtl));"
    assert text.count(old_load) == 1
    text = text.replace(old_load, "")
    old = "if (image_edsk[ds0] && i_weak_multiple) begin"
    assert text.count(old) == 1
    text = text.replace(old, "if (image_edsk[ds0] && (i_weak_multiplier[2] || i_weak_multiplier[1])) begin")
    old = "i_weak_multiple <= sd_weak_multiple(i_sector_size - i_bytes_to_read, i_bytes_to_read);"
    assert text.count(old) == 1
    text = text.replace(old, "if (i_bytes_to_read != 16'd0) i_weak_multiplier <= i_weak_multiplier - 3'd1;")
    rows = re.findall(r"^\s*i_bytes_three\s*<=.*\n", text, re.M)
    assert len(rows) == 3, len(rows)
    text = re.sub(r"^\s*i_bytes_three\s*<=.*\n", "", text, flags=re.M)
    assert not re.search(r"\bi_bytes_three\b|\bi_weak_multiple\b", text)
    assert text.count("i_weak_multiplier <=") == 2
    return text
