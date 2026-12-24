/* Addresses count from the start of the image. The gate's memory lies between its code and what is only read. */
SECTIONS {
  . = 0x1000;
  .text : { *(.text) }
  CELL0 = 0x3000;
  RUNNING = 0x3008;
  PAGECODE = 0x300c;
  STD = 0x3010;
  GOT = 0x3030;
  MORE = 0x3040;
  SCRATCH = 0x3080;
  WITHIN = 0x3ff0;
  FUNCTIONS = 0x3ff8;
  NAME = 0x4000;
  LINE = 0x6000;
  WIDE = 0x10000;
  . = 0x23000;
  .imports : { *(.imports) }
}
