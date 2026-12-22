SECTIONS {
  . = 0x400000 + 176;
  .text : { *(.text) }
  CELL0 = 0x600000;
  ARGS = 0x600008;
  NAME = 0x601000;
  WORDS = 0x602000;
  ALTSTACK = 0x60c000;
}
