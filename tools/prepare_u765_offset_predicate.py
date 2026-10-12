#!/usr/bin/env python3
"""Original isolated transform: store a correlated nonzero tag with each offset.

Same synchronous RAM read/write bypass latency. Preserve inherited u765 headers.
Only entries written through this port are qualified; power-up contents unknown.
"""
def transform(text, *, reject_zero_tracks=False, single_response=False):
    pairs={
        'logic [15:0] image_track_offsets[1024];':'logic [16:0] image_track_offsets[1024]; // bit16 is the correlated nonzero tag',
        'reg   [15:0] image_track_offsets_out, image_track_offsets_in;':'reg   [15:0] image_track_offsets_out, image_track_offsets_in;\nreg image_track_offset_present;',
        'image_track_offsets[{ds0, image_track_offsets_addr}] <= image_track_offsets_out;':'image_track_offsets[{ds0, image_track_offsets_addr}] <= {(|image_track_offsets_out), image_track_offsets_out};',
        'image_track_offsets_in <= image_track_offsets_out;':'image_track_offsets_in <= image_track_offsets_out;\n        image_track_offset_present <= |image_track_offsets_out;',
        'image_track_offsets_in <= image_track_offsets[{ds0, image_track_offsets_addr}];':'image_track_offsets_in <= image_track_offsets[{ds0, image_track_offsets_addr}][15:0];\n        image_track_offset_present <= image_track_offsets[{ds0, image_track_offsets_addr}][16];',
        'if (image_track_offsets_in) begin':'if (image_track_offset_present) begin',
        'if (image_ready[ds0] && image_track_offsets_in) begin':'if (image_ready[ds0] && image_track_offset_present) begin',
    }
    for old,new in pairs.items():
        if text.count(old)!=1:raise RuntimeError('Changed offset predicate scope: '+old)
        text=text.replace(old,new)
    if single_response:
        changes={
            'reg   [15:0] image_track_offsets_out, image_track_offsets_in;\nreg image_track_offset_present;': 'reg [15:0] image_track_offsets_out;\nreg [16:0] image_track_offset_response;\nwire [15:0] image_track_offsets_in = image_track_offset_response[15:0];\nwire image_track_offset_present = image_track_offset_response[16];',
            'image_track_offsets_in <= image_track_offsets_out;\n        image_track_offset_present <= |image_track_offsets_out;': 'image_track_offset_response <= {(|image_track_offsets_out), image_track_offsets_out};',
            'image_track_offsets_in <= image_track_offsets[{ds0, image_track_offsets_addr}][15:0];\n        image_track_offset_present <= image_track_offsets[{ds0, image_track_offsets_addr}][16];': 'image_track_offset_response <= image_track_offsets[{ds0, image_track_offsets_addr}];',
        }
        for old,new in changes.items():
            if text.count(old)!=1:raise RuntimeError('Changed full-word RAM response scope')
            text=text.replace(old,new)
    if reject_zero_tracks:
        old="image_ready[i_current_drive] <= 1;"
        if text.count(old)!=1:raise RuntimeError("Changed image readiness publication scope")
        text=text.replace(old,"image_ready[i_current_drive] <= |image_tracks[i_current_drive]; // reject empty metadata table")
    return text
