#!/usr/bin/env python3
"""Factor the accepted-read seek increment from the EXEC6 priority mux chain."""

def transform(text):
    state = "\t\t\tCOMMAND_RW_DATA_EXEC6:\n"
    assert text.count(state) == 1
    start = text.index(state)
    # Bound the transformation to the existing EXEC6 state body.
    next_state = text.index("\n\t\t\tCOMMAND_RW_DATA_EXEC7:", start)
    body = text[start:next_state]
    old = "\t\t\t\t\t\ti_seek_pos <= i_seek_plus_one;\n"
    assert body.count(old) == 1
    body = body.replace(old, "", 1)
    closing = "\t\t\tend\n"
    assert body.endswith(closing)
    body = body[:-len(closing)] + '''
				// Keep the accepted-byte seek increment as a shallow explicit enable.
				if (!i_bytes_done && !i_timeout_done && m_status[UPD765_MAIN_RQM] &&
					!i_write && !old_rd && rd && a0 && i_sector_live)
					i_seek_pos <= i_seek_plus_one;
			end
'''
    return text[:start] + body + text[next_state:]
