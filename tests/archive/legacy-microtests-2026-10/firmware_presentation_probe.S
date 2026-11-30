.section .text
.global _start
_start:
 li t0,0x50000100 # Synthetic fixture decode only.
 lw t1,24(t0)
 li t2,1
 bne t1,t2,fail
 li t3,0x60000000
 li t1,1
 sw t1,4(t3) # Emulated APF pad changes after this CPU marker.
1: lw t1,16(t0)
 andi t2,t1,16
 beqz t2,1b
 li t2,0x10000010
 bne t1,t2,fail
 li t1,3
 sw t1,0(t0)
 li t1,0x12345678
 sw t1,4(t0)
 li t1,0x00010041
 sw t1,8(t0)
 li t1,1
 sw t1,12(t0)
 sb zero,0(t0) # Invalid partial access; cannot change staged state.
 lw t1,20(t0)
 andi t1,t1,2
 beqz t1,fail
 li t1,2
 sw t1,20(t0)
2: lw t1,20(t0)
 andi t2,t1,1
 beqz t2,2b
 andi t2,t1,2
 bnez t2,fail
 li t1,0x0705
 sw t1,0(t0)
 li t1,0x89abcdef
 sw t1,4(t0)
 li t1,0x00010100
 sw t1,8(t0)
 li t1,1
 sw t1,12(t0)
 li t1,0x1234abcd
 sw t1,0(t3)
3: j 3b
fail:
 li t3,0x60000000
 li t1,0xdeadbeef
 sw t1,0(t3)
4: j 4b
