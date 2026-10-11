ENTRY(_start)

MEMORY {
    ROM (rx)  : ORIGIN = 0x00000000, LENGTH = 16K
    RAM (rwx) : ORIGIN = 0x10000000, LENGTH = 16K 
}

SECTIONS {
  __stacktop = ORIGIN(RAM) + LENGTH(RAM);
  /* Minimum reserved stack; whole-program high-water remains a separate gate. */
  __stack_limit = __stacktop - 1024;

  . = ORIGIN(ROM);
  .text :
  {
    /* Do not depend on object filename or path matching for the reset vector. */
    KEEP(*(.text.start))
    start*(.text)
    *(.text)
    *(.text.*)
    *(.rodata)
    *(.rodata.*)
  } > ROM

  . = ORIGIN(RAM);
  .data :
  {
    . = ALIGN(4);
    _data_start = .;
    *(.sdata)
    *(.sdata.*)
    *(.data)
    *(.data.*)
    _data_end = .;
  } > RAM AT> ROM
  .bss :
  {
    . = ALIGN(4);
    _bss_start = .;
    *(.sbss)
    *(.sbss.*)
    *(.bss)
    *(.bss.*)
    _bss_end = .;
  } > RAM
  _idata_start = LOADADDR(.data);

  ASSERT(_start == ORIGIN(ROM), "_start must match the PicoRV32 reset vector")
  ASSERT((__stacktop & 15) == 0, "stack top must be ABI aligned")
  ASSERT(_data_end <= _bss_start, "data and BSS must not overlap")
  ASSERT(_bss_end <= __stack_limit, "RAM globals must leave at least 1KiB stack")
}
