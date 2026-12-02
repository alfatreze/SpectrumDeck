/* C storage initialization added by SpectrumDeck; upstream reset scaffold retained. */
.section .text.start,"ax",@progbits
.globl _start
_start:
    /* Reset may retain work RAM. Initialize C storage before entering main.
     * Byte loops handle empty sections and unaligned final bytes without
     * touching alignment gaps or stack space. No runtime helper is needed. */
    .option push
    .option norelax
    la sp, __stacktop
    la t0, _idata_start
    la t1, _data_start
    la t2, _data_end
1:
    bgeu t1, t2, 2f
    lbu t3, 0(t0)
    sb t3, 0(t1)
    addi t0, t0, 1
    addi t1, t1, 1
    j 1b
2:
    la t1, _bss_start
    la t2, _bss_end
    addi t3, t2, -3
3:
    bgeu t1, t3, 31f
    sw zero, 0(t1)
    addi t1, t1, 4
    j 3b
31:
    bgeu t1, t2, 4f
    sb zero, 0(t1)
    addi t1, t1, 1
    j 31b
4:
    call main
    ebreak
    .option pop
