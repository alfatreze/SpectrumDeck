#!/usr/bin/env python3
"""Move U765 seek-position writes into an equivalent dedicated sequential process."""
import re


MOVED_DECLARATIONS = {
    "image_edsk", "next_weak_sector", "old_rd", "i_seek_pos", "i_sector_c",
    "i_sector_h", "i_sector_r", "i_sector_n", "i_current_sector", "i_weak_sector",
    "i_timeout_done", "i_sector_live", "i_bytes_done", "i_bytes_to_read",
    "i_sector_size", "i_rtrack", "i_write", "i_c", "i_h", "i_r", "i_n",
    "i_weak_skips",
}


def transform(text: str) -> str:
    # Lift only the FDC state used by the separate seek-position process.
    decl_start = text.find("\t//per-drive data\n")
    decl_end_match = re.search(r"\n\s*// Blocking temporaries", text[decl_start:]) if decl_start >= 0 else None
    decl_end = decl_start + decl_end_match.start() if decl_end_match else -1
    fdc_anchor = "always @(posedge clk_sys) begin\n"
    fdc_blocks = list(re.finditer(re.escape(fdc_anchor), text))
    if decl_start < 0 or decl_end < 0 or len(fdc_blocks) != 2:
        raise ValueError("could not locate the FDC-local declaration block")
    local_block = text[decl_start:decl_end]
    moved_lines = []
    kept_lines = []
    for line in local_block.splitlines(keepends=True):
        if line.lstrip().startswith("reg ") and any(re.search(r"\b" + re.escape(name) + r"\b", line) for name in MOVED_DECLARATIONS):
            moved_lines.append(line)
        else:
            kept_lines.append(line)
    declarations = "".join(moved_lines)
    for name in MOVED_DECLARATIONS:
        if not re.search(r"\b" + re.escape(name) + r"\b", declarations):
            raise ValueError(f"could not lift required FDC signal {name}")
    replacement_block = "".join(kept_lines)
    text = text[:decl_start] + replacement_block + text[decl_end:]
    fdc_blocks = list(re.finditer(re.escape(fdc_anchor), text))
    insert_at = fdc_blocks[1].start()
    text = text[:insert_at] + declarations + "\n\n" + text[insert_at:]

    # Remove the five update sites from the large controller process. The new
    # process below preserves the old state/priority conditions and CE/reset
    # behavior. The accepted-read branch intentionally retains its full nested
    # priority chain, including procedural if/X semantics.
    replacements = [
        ("i_seek_pos <= {image_track_offsets_in+1'd1,8'd0}; //TrackInfo+256bytes", ""),
        ("i_seek_pos <= i_seek_plus_sector;", ""),
        ("i_seek_pos <= i_seek_plus_bytes;", ""),
        ("i_seek_pos <= i_seek_plus_one;", ""),
    ]
    # The plus-one assignment occurs in EXEC6 and EXEC7; remove both exact sites.
    for old, new in replacements[:3]:
        if text.count(old) != 1:
            raise ValueError(f"expected exactly one seek update: {old!r}")
        text = text.replace(old, new, 1)
    accepted_read = re.compile(
        r"\s*// Keep the accepted-byte seek increment as a shallow explicit enable\.\n"
        r"\s*if \(!i_bytes_done && !i_timeout_done && m_status\[UPD765_MAIN_RQM\] &&\n"
        r"\s*!i_write && !old_rd && rd && a0 && i_sector_live\)\n"
        r"\s*i_seek_pos <= i_seek_plus_one;"
    )
    text, accepted_count = accepted_read.subn("", text)
    if accepted_count != 1 or text.count(replacements[3][0]) != 1:
        raise ValueError("expected R16 accepted-read and EXEC7 plus-one seek updates")
    text = text.replace(replacements[3][0], "", 1)

    block = r'''

// Keep the 32-bit seek-position register out of the controller's shared
// sequential assignment tree. This reproduces each original write condition
// at the same enabled edge; it does not add a pipeline stage.
always @(posedge clk_sys) begin
    if (!reset && ce) begin
        case (state)
            COMMAND_RW_DATA_EXEC2:
                if (~sd_busy & ~buff_wait)
                    i_seek_pos <= {(image_track_offsets_in+1'd1),8'd0};

            COMMAND_RW_DATA_EXEC4:
                if ((i_rtrack && i_current_sector == i_r) ||
                    (~i_rtrack && i_sector_c == i_c && i_sector_r == i_r &&
                     i_sector_h == i_h && (i_sector_n == i_n || !i_n))) begin
                    // Match found: the original branch leaves seek position unchanged.
                end else begin
                    i_seek_pos <= i_seek_pos + {16'd0,i_sector_size};
                end

            COMMAND_RW_DATA_EXEC_WEAK:
                if (image_edsk[ds0] && (i_weak_skips != 2'd0)) begin
                    if (i_weak_sector != next_weak_sector[ds0])
                        i_seek_pos <= i_seek_pos + {16'd0,i_bytes_to_read};
                end

            COMMAND_RW_DATA_EXEC6:
                if (~sd_busy & ~buff_wait) begin
                    if (i_bytes_done) begin
                        // Preserve the higher-priority terminal branch.
                    end else if (i_timeout_done) begin
                        // Preserve the higher-priority timeout branch.
                    end else if (~m_status[UPD765_MAIN_RQM]) begin
                        // Preserve the request-ready branch.
                    end else if (~i_write & ~old_rd & rd & a0) begin
                        if (i_sector_live)
                            i_seek_pos <= i_seek_pos + 32'd1;
                    end
                end

            COMMAND_RW_DATA_EXEC7:
                if (i_sector_live)
                    i_seek_pos <= i_seek_pos + 32'd1;

            default: ;
        endcase
    end
end
'''
    if text.count("endmodule") < 1:
        raise ValueError("expected a top-module end")
    # Guard against accidental incomplete removal or multiple ownership.
    if re.search(r"i_seek_pos\s*<=", text):
        raise ValueError("unexpected remaining seek-position assignment")
    return text.replace("endmodule", block + "\nendmodule", 1)
