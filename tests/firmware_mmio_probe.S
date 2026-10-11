.section .text.start,"ax",@progbits
.global _start
_start:
    li sp, 0x10004000
    li s0, 100
again:
    la s1, addresses
    li s2, 19
    li s3, 0x10000000
read_word:
    lw t0, 0(s1)
    lw t1, 0(t0)
    sw t1, 0(s3)
    lw t2, 0(s3)
    bne t1, t2, fail
    addi s1, s1, 4
    addi s3, s3, 4
    addi s2, s2, -1
    bnez s2, read_word
    addi s0, s0, -1
    bnez s0, again
    li t0, 0x30000000
    li t1, 0x600d600d
    sw t1, 0(t0)
    j .
fail:
    li t0, 0x30000000
    li t1, 0xbad0bad0
    sw t1, 0(t0)
    j .
.align 2
addresses:
.word 0x300000f0,0x30000200,0x30000204,0x30000208
.word 0x40000004,0x40000008,0x4000000c,0x40000010,0x4000001c
.word 0x40000020,0x40000024,0x40000100,0x40000104,0x40000110
.word 0x4000011c,0x40000204,0x40000400,0x40000404,0x4000fffc
