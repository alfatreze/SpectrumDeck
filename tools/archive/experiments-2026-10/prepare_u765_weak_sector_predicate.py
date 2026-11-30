#!/usr/bin/env python3
"""Move weak-sector 2x/3x/4x decode off the FDC state-select cone.

Builds on the already-proven joint control-cone candidate. The predicate is
captured when a matching sector's requested byte count is established, then
recomputed on each weak-sector skip. No wait state or functional edge is added.
"""
import re


def transform(text):
    # Input must already contain the proven joint-r2 derived-control rewrite.
    assert text.count("reg i_timeout_done, i_sector_live;") == 1
    text = text.replace(
        "reg i_timeout_done, i_sector_live;",
        "reg i_timeout_done, i_sector_live, i_weak_multiple;",
    )
    declaration = "function automatic [15:0] sd_requested_bytes(input [7:0] size_code, dtl);"
    assert text.count(declaration) == 1
    # Preserve the source comparisons' explicit 17-bit and 18-bit extension.
    function = '''\tfunction automatic sd_weak_multiple(input [15:0] sector, input [15:0] bytes);
\t\treg [16:0] triple;
\t\tbegin
\t\t\ttriple = {bytes,1'b0} + {1'b0,bytes};
\t\t\tsd_weak_multiple = ({1'b0,sector} == {bytes,1'b0}) ||
\t\t\t\t({1'b0,sector} == triple) ||
\t\t\t\t({2'b0,sector} == {bytes,2'b00});
\t\tend
\tendfunction
'''
    text = text.replace(declaration, function + declaration)
    old = "i_weak_sector <= 0;"
    new = old + "\n\t\t\t\t\ti_weak_multiple <= sd_weak_multiple(i_sector_size, sd_requested_bytes(i_n, i_dtl));"
    assert text.count(old) == 1
    text = text.replace(old, new)
    old = '''\t\t\tif (image_edsk[ds0] &&
\t\t\t\t(i_sector_size == { i_bytes_to_read, 1'b0 } || // 2 weak sectors
\t\t\t\t(i_sector_size == i_bytes_three) || // 3 weak sectors
\t\t\t\t(i_sector_size == { i_bytes_to_read, 2'b00 } ))) begin // 4 weak sectors'''
    assert text.count(old) == 1
    text = text.replace(old, '''\t\t\tif (image_edsk[ds0] && i_weak_multiple) begin''')
    old = "i_sector_live <= (i_sector_size != i_bytes_to_read);"
    new = old + "\n\t\t\t\t\ti_weak_multiple <= sd_weak_multiple(i_sector_size - i_bytes_to_read, i_bytes_to_read);"
    assert text.count(old) == 1
    text = text.replace(old, new)
    assert len(re.findall(r"\bi_weak_multiple\s*<=", text)) == 2
    assert "i_sector_size == { i_bytes_to_read" not in text
    return text
