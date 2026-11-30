#!/usr/bin/env python3
"""Exhaustive binary model of parallel priority guards over shared conditions and bank SOP."""
from itertools import product

def reference(ts, mc, inc, xy, alt, dh, wh, mulu, ldhlsp, reg_a):
    phase = ts == 2 or (ts == 3 and mc == 1 and ((inc >> 2) & 1) == 1)
    if phase and xy == 0: return 1 << ((alt << 2) | (inc & 3))
    if phase and (inc & 3) == 2: return 1 << ((xy & 2) | 3)
    if dh and ts == 3: return 1 << ((alt << 2) | 2)
    if (dh or mulu) and ts == 4: return 1 << ((alt << 2) | 1)
    if wh and xy == 0 and ts == 4: return 1 << ((alt << 2) | 2)
    if wh and ts == 4: return 1 << ((xy & 2) | 3)
    if ldhlsp and ts == 4: return 1 << 2
    return 1 << reg_a

def candidate(ts, mc, inc, xy, alt, dh, wh, mulu, ldhlsp, reg_a):
    phase = ts == 2 or (ts == 3 and mc == 1 and ((inc >> 2) & 1) == 1)
    cond = [phase and xy == 0, phase and (inc & 3) == 2, dh and ts == 3,
            (dh or mulu) and ts == 4, wh and xy == 0 and ts == 4,
            wh and ts == 4, ldhlsp and ts == 4]
    take = [c and not any(cond[:i]) for i,c in enumerate(cond)]
    take.append(not any(cond))
    address = [(alt << 2) | (inc & 3), (xy & 2) | 3, (alt << 2) | 2,
               (alt << 2) | 1, (alt << 2) | 2, (xy & 2) | 3, 2, reg_a]
    select = 0
    for enabled, bank in zip(take, address):
        if enabled: select |= 1 << bank
    return select

def main():
    checked = 0
    for args in product(range(8), range(8), range(16), range(4), range(2),
                         range(2), range(2), range(2), range(2), range(8)):
        expected, actual = reference(*args), candidate(*args)
        assert expected == actual and actual.bit_count() == 1, (args, expected, actual)
        checked += 1
    assert checked == 1_048_576
    print(f"PASS {checked} r10 shared-condition/parallel-priority/address/SOP combinations")

if __name__ == '__main__': main()
