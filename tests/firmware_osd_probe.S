.section .text.start,"ax",@progbits
.global _start
_start:
    li s0, 0x20000000
    li s1, 4096
    li s2, 0
fill:
    add t0, s0, s2
    xori t1, s2, 0x5a
    sb t1, 0(t0)
    addi s2, s2, 1
    bltu s2, s1, fill
    li s2, 0
verify:
    add t0, s0, s2
    lbu t1, 0(t0)
    xori t2, s2, 0x5a
    andi t2, t2, 255
    bne t1, t2, fail
    // Synthetic glyph-style read-modify-write, separate from native firmware.
    xori t1, t1, 255
    sb t1, 0(t0)
    lbu t2, 0(t0)
    bne t1, t2, fail
    addi s2, s2, 1
    bltu s2, s1, verify
    li t1, 0x87654321
    sw t1, 12(s0)
    lw t2, 12(s0)
    bne t1, t2, fail
    li t1, 0x4321
    lhu t2, 12(s0)
    bne t1, t2, fail
    li t1, 0xabcd
    sh t1, 14(s0)
    lhu t2, 14(s0)
    bne t1, t2, fail
    li t1, 0xabcd4321
    lw t2, 12(s0)
    bne t1, t2, fail
    li t1, 0x600d600d
    j report
fail:
    li t1, 0xbad0bad0
report:
    li t0, 0x30000000
    sw t1, 0(t0)
    j .
