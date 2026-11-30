#!/usr/bin/env python3
"""Isolated byte-count zero predicate, maintained at all three actual writers.

No count or state capture moves; inherited reset holds the count and predicate.
Never apply to a frozen directory in place.
"""
import re
LOAD="i_bytes_to_read <= i_n ? (8'h80 << (i_n[3] ? 4'h8 : i_n[2:0])) : i_dtl;"
def transform(text):
    assert len(re.findall(r'\bi_bytes_to_read\s*<=',text))==3,'Review every byte-count writer'
    anchor='reg [15:0] i_bytes_to_read;'
    assert text.count(anchor)==1
    text=text.replace(anchor,anchor+'\n\treg i_bytes_done; // correlated with the held byte count after its first load')
    anchor='always @(posedge clk_sys) begin\n\n   //prefix internal CE protected registers'
    assert text.count(anchor)==1
    helper="""function automatic [15:0] sd_requested_bytes(input [7:0] size_code, dtl);
    sd_requested_bytes = size_code ? (8'h80 << (size_code[3] ? 4'h8 : size_code[2:0])) : dtl;
endfunction

"""
    text=text.replace(anchor,helper+anchor)
    assert text.count(LOAD)==1
    text=text.replace(LOAD,'i_bytes_to_read <= sd_requested_bytes(i_n, i_dtl);\n\t\t\t\t\ti_bytes_done <= (sd_requested_bytes(i_n, i_dtl) == 16\'d0);')
    anchor="i_bytes_to_read <= i_bytes_to_read - 1'd1;"
    assert text.count(anchor)==2
    text=text.replace(anchor,anchor+"\n\t\t\t\t\ti_bytes_done <= (i_bytes_to_read == 16'd1);")
    assert text.count('if (!i_bytes_to_read) begin')==1
    return text.replace('if (!i_bytes_to_read) begin','if (i_bytes_done) begin')
