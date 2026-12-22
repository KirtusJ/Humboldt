SECTIONS {
    . = 0x1000;
    TEXTBASE = 0;
    .text : { *(.text) . = ALIGN(4096); }
    DATABASE = .;
    .data : { *(.data) }
    DATAEND = .;
    /DISCARD/ : { *(.note*) *(.bss) *(.comment) }
}
