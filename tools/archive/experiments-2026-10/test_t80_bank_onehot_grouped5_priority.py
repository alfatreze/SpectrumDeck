#!/usr/bin/env python3
"""Exhaustively compare grouped5-priority ID16 bank selection with its ordered reference."""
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
    take = [c and not any(cond[:i]) for i, c in enumerate(cond)]
    take[4] = not any(cond[:4]) and cond[4]
    take[5] = not any(cond[:5]) and cond[5]
    for i in range(6, 7):
        take[i] = not any(cond[:i]) and cond[i]
    take.append(not any(cond))
    address = [(alt << 2) | (inc & 3), (xy & 2) | 3, (alt << 2) | 2,
               (alt << 2) | 1, (alt << 2) | 2, (xy & 2) | 3, 2, reg_a]
    selected = 0
    for enabled, bank in zip(take, address):
        if enabled: selected |= 1 << bank
    return selected


def main():
    checked = 0
    for args in product(range(8), range(8), range(16), range(4), range(2),
                        range(2), range(2), range(2), range(2), range(8)):
        expected, actual = reference(*args), candidate(*args)
        assert expected == actual and actual.bit_count() == 1, (args, expected, actual)
        checked += 1
    assert checked == 1_048_576
    print(f"PASS {checked} grouped5-priority/address/SOP combinations")


if __name__ == '__main__': main()
