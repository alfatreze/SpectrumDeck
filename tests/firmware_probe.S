.section .text.start,"ax",@progbits
.global _start
_start:
    li t0, 0x10000000
    li t1, 0x12345678
    sw t1, 0(t0)
    lw t2, 0(t0)
    bne t1, t2, fail
    li t3, 0xab
    sb t3, 1(t0)
    li t1, 0x1234ab78
    lw t2, 0(t0)
    bne t1, t2, fail
    lbu t2, 1(t0)
    bne t3, t2, fail
    li t3, 0xcdef
    sh t3, 2(t0)
    li t1, 0xcdefab78
    lw t2, 0(t0)
    bne t1, t2, fail
    lhu t2, 2(t0)
    bne t3, t2, fail
    li t3, 7
    mul t4, t3, t3
    li t5, 49
    bne t4, t5, fail
    li a0, 0x30000000
    li a1, 0x600d600d
    sw a1, 0(a0)
    ebreak
fail:
    li a0, 0x30000000
    li a1, 0xbad00bad
    sw a1, 0(a0)
    ebreak
