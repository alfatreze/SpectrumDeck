//#include "custom_ops.S"

.section .text.start,"ax",@progbits
.globl _start
_start:
    la    sp, __stacktop
	call main
	ebreak
	
