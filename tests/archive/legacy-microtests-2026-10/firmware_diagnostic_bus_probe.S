.section .text
.global _start
_start:
  li t0, 0x50000000 # Synthetic fixture decode, not production allocation.
  li t1, 0x345
  sw t1, 0(t0)
  li t1, 0x12345678
  sw t1, 4(t0)
  li t1, 0x1234
  sw t1, 8(t0)
  li t1, 65
  sw t1, 12(t0)
  li t1, 1
  sw t1, 16(t0)
  lw t1, 48(t0)
  li t2, 1
  bne t1,t2, fail
  lw t1, 24(t0)
  li t2, 85
  bne t1,t2, fail
  sw t1, 32(t0)
  li t1, 3
  sw t1, 36(t0)
  lw t1, 40(t0)
  li t2, 123
  bne t1,t2, fail
  lw t1, 44(t0)
  li t2, 0x1234
  bne t1,t2, fail
  li t1, 2
  sw t1, 16(t0)
  li t1, 4
  sw t1, 16(t0)
  sb zero, 0(t0) # Deliberately rejected partial descriptor write.
  lw t1, 20(t0)
  andi t1, t1, 64
  beq t1, zero, fail
  li t1, 8
  sw t1, 16(t0)
  lw t1, 20(t0)
  andi t1, t1, 64
  bne t1, zero, fail
  li t0, 0x60000000
  li t1, 0x1234abcd
  sw t1, 0(t0)
1: j 1b
fail:
  li t0, 0x60000000
  li t1, 0xdeadbeef
  sw t1, 0(t0)
2: j 2b
