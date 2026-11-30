#!/usr/bin/env python3
"""Exhaustively compare r7's direct bank-select priority with T80 RegAddrA.

This checks the binary control-space algebra only. Paired CPU traces and the
VHDL bank oracle are separate evidence; this does not cover metavalue behavior.
"""
from itertools import product


def addr_onehot(a):
    return 1 << a


def reference_addr(ts, mc, inc, xy, alt, dh, wh, mulu, ldhlsp, reg_a):
    step = ts == 2 or (ts == 3 and mc == 1 and ((inc >> 2) & 1) == 1)
    if step and xy == 0:
        return (alt << 2) | (inc & 3)
    if step and (inc & 3) == 2:
        return (xy & 2) | 3
    if dh and ts == 3:
        return (alt << 2) | 2
    if (dh or mulu) and ts == 4:
        return (alt << 2) | 1
    if wh and xy == 0 and ts == 4:
        return (alt << 2) | 2
    if wh and ts == 4:
        return (xy & 2) | 3
    if ldhlsp and ts == 4:
        return 2
    return reg_a


def candidate_select(ts, mc, inc, xy, alt, dh, wh, mulu, ldhlsp, reg_a):
    # The candidate applies the same ordered conditions, but maps each chosen
    # 3-bit address directly to a one-hot bank before the banked ID16 reduction.
    step = ts == 2 or (ts == 3 and mc == 1 and ((inc >> 2) & 1) == 1)
    if step and xy == 0:
        return addr_onehot((alt << 2) | (inc & 3))
    if step and (inc & 3) == 2:
        return addr_onehot((xy & 2) | 3)
    if dh and ts == 3:
        return addr_onehot((alt << 2) | 2)
    if (dh or mulu) and ts == 4:
        return addr_onehot((alt << 2) | 1)
    if wh and xy == 0 and ts == 4:
        return addr_onehot((alt << 2) | 2)
    if wh and ts == 4:
        return addr_onehot((xy & 2) | 3)
    if ldhlsp and ts == 4:
        return addr_onehot(2)
    return addr_onehot(reg_a)


def main():
    checks = 0
    for values in product(range(8), range(8), range(16), range(4), range(2),
                          range(2), range(2), range(2), range(2), range(8)):
        expected = addr_onehot(reference_addr(*values))
        actual = candidate_select(*values)
        assert actual == expected, (values, expected, actual)
        assert actual.bit_count() == 1, (values, actual)
        checks += 1
    assert checks == 1_048_576
    print(f"PASS {checks} binary priority/address combinations")


if __name__ == "__main__":
    main()
