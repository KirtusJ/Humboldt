/* A position-independent executable. Its header has 288 bytes. Then the gate's memory, then the archive. */
SECTIONS {
  . = 288;
  .text : { *(.text) }
  CELL0 = 0x10000;
  ARGS = 0x10008;
  RUNNING = 0x10010;
  WITHIN = 0x10018;
  FUNCTIONS = 0x10020;
  NAME = 0x11000;
  WORDS = 0x12000;
  ALTSTACK = 0x1c000;
  ARCHIVE = 0x30000 + 288 + SIZEOF(.text);
}
