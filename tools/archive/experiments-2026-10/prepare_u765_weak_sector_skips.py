#!/usr/bin/env python3
"""Replace the weak-sector boolean with a 2-bit remaining-skip count."""
import re

def transform(text):
    old = "reg i_timeout_done, i_sector_live, i_weak_multiple;"
    assert text.count(old) == 1
    text = text.replace(old, "reg i_timeout_done, i_sector_live;\n    reg [1:0] i_weak_skips;")
    assert text.count("reg [16:0] i_bytes_three;") == 1
    text = text.replace("reg [16:0] i_bytes_three;", "")
    declaration = "function automatic [15:0] sd_requested_bytes(input [7:0] size_code, dtl);"
    assert text.count(declaration) == 1
    function = '''function automatic [1:0] sd_weak_skips(input [15:0] sector, input [15:0] bytes);
    reg [16:0] triple;
    begin
        triple = {bytes,1'b0} + {1'b0,bytes};
        if ({2'b0,sector} == {bytes,2'b00}) sd_weak_skips = 2'd3;
        else if ({1'b0,sector} == triple) sd_weak_skips = 2'd2;
        else if ({1'b0,sector} == {bytes,1'b0}) sd_weak_skips = 2'd1;
        else sd_weak_skips = 2'd0;
    end
endfunction
'''
    text = text.replace(declaration, function + declaration)
    old = "i_weak_sector <= 0;"
    assert text.count(old) == 1
    text = text.replace(old, old + "\n\t\t\t\t\ti_weak_skips <= sd_weak_skips(i_sector_size, sd_requested_bytes(i_n, i_dtl));")
    old = "i_weak_multiple <= sd_weak_multiple(i_sector_size, sd_requested_bytes(i_n, i_dtl));"
    assert text.count(old) == 1
    text = text.replace(old, "")
    old = "if (image_edsk[ds0] && i_weak_multiple) begin"
    assert text.count(old) == 1
    text = text.replace(old, "if (image_edsk[ds0] && (i_weak_skips != 2'd0)) begin")
    old = "i_weak_multiple <= sd_weak_multiple(i_sector_size - i_bytes_to_read, i_bytes_to_read);"
    assert text.count(old) == 1
    text = text.replace(old, "if (i_bytes_to_read != 16'd0) i_weak_skips <= i_weak_skips - 2'd1;")
    rows = re.findall(r"^\s*i_bytes_three\s*<=.*\n", text, re.M)
    assert len(rows) == 3, len(rows)
    text = re.sub(r"^\s*i_bytes_three\s*<=.*\n", "", text, flags=re.M)
    assert not re.search(r"\bi_bytes_three\b|\bi_weak_multiple\b", text)
    assert text.count("i_weak_skips <=") == 2
    return text
