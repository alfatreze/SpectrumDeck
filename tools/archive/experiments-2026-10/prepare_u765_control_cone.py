#!/usr/bin/env python3
"""Joint FDC terminal/weak predicates and late-mux seek arithmetic experiment.

Atomic derived-state maintenance, same captured count/sector/timeout/seek values,
branch priority and functional CE. No reset/capture latency or SDC changes.
"""
from prepare_u765_byte_predicate import transform as byte_transform
import re
def transform(text):
    assert len(re.findall(r'\bi_sector_size(?:\[[^]]+\])?\s*<=',text))==6
    assert len(re.findall(r'\bi_timeout\s*<=',text))==4
    text=byte_transform(text)
    anchor='reg i_bytes_done;'
    text=text.replace(anchor,'''reg i_timeout_done, i_sector_live;
    reg [16:0] i_bytes_three;
    (* keep = "true" *) reg [31:0] i_seek_plus_one, i_seek_plus_sector, i_seek_plus_bytes;
    reg i_bytes_done;''')
    anchor='\tbuff_wait <= 0;'
    assert text.count(anchor)==1
    text=text.replace(anchor,'''    // Blocking temporaries are consumed later in this same edge process;
    // they do not add sequential stages. Retain separate arithmetic results.
    i_seek_plus_one = i_seek_pos + 32'd1;
    i_seek_plus_sector = i_seek_pos + {16'd0,i_sector_size};
    i_seek_plus_bytes = i_seek_pos + {16'd0,i_bytes_to_read};
'''+anchor)
    changes={
     "if (!image_edsk[ds0]) i_sector_size <= 8'h80 << buff_data_in[2:0];": "if (!image_edsk[ds0]) begin i_sector_size <= 8'h80 << buff_data_in[2:0]; i_sector_live <= ((16'h0080 << buff_data_in[2:0]) != 16'd0); end",
     "6: if (image_edsk[ds0]) i_sector_size[7:0] <= buff_data_in;": "6: if (image_edsk[ds0]) begin i_sector_size[7:0] <= buff_data_in; i_sector_live <= (|i_sector_size[15:8]) || (|buff_data_in); end",
     "if (image_edsk[ds0]) i_sector_size[15:8] <= buff_data_in;": "if (image_edsk[ds0]) begin i_sector_size[15:8] <= buff_data_in; i_sector_live <= (|i_sector_size[7:0]) || (|buff_data_in); end",
     "i_sector_size <= i_sector_size - i_bytes_to_read;": "i_sector_size <= i_sector_size - i_bytes_to_read;\n                    i_sector_live <= (i_sector_size != i_bytes_to_read);",
     "i_bytes_done <= (sd_requested_bytes(i_n, i_dtl) == 16'd0);": "i_bytes_done <= (sd_requested_bytes(i_n, i_dtl) == 16'd0);\n                    i_bytes_three <= {sd_requested_bytes(i_n, i_dtl),1'b0} + sd_requested_bytes(i_n, i_dtl);",
     "if (!i_timeout) begin": "if (i_timeout_done) begin",
     "(i_sector_size == ({ i_bytes_to_read, 1'b0 } + i_bytes_to_read))": "(i_sector_size == i_bytes_three)",
     "i_timeout <= i_timeout - 1'd1;": "i_timeout <= i_timeout - 1'd1;\n                    i_timeout_done <= (i_timeout == 20'd1);",
     "i_seek_pos <= i_seek_pos + i_sector_size;": "i_seek_pos <= i_seek_plus_sector;",
     "i_seek_pos <= i_seek_pos + i_bytes_to_read;": "i_seek_pos <= i_seek_plus_bytes;",
    }
    for old,new in changes.items():assert text.count(old)==1,old;text=text.replace(old,new)
    changes={
     "i_sector_size <= i_sector_size - 1'd1;": (2,"i_sector_size <= i_sector_size - 1'd1;\n                    i_sector_live <= (i_sector_size != 16'd1);"),
     "i_bytes_done <= (i_bytes_to_read == 16'd1);": (2,"i_bytes_done <= (i_bytes_to_read == 16'd1);\n                    i_bytes_three <= (i_bytes_to_read == 16'd0) ? 17'h0fffd : i_bytes_three - 17'd3;"),
     "i_timeout <= OVERRUN_TIMEOUT;": (3,"i_timeout <= OVERRUN_TIMEOUT;\n                    i_timeout_done <= (OVERRUN_TIMEOUT == 0);"),
     "if (i_sector_size) begin": (2,"if (i_sector_live) begin"),
     "i_seek_pos <= i_seek_pos + 1'd1;": (2,"i_seek_pos <= i_seek_plus_one;"),
    }
    for old,(count,new) in changes.items():assert text.count(old)==count,old;text=text.replace(old,new)
    return text
