# Steelman

## The claim

> A model can write a program from one page, and a computer can run it at a speed near compiled code without trusting the model, the compiler or the translator. The same program runs unchanged on a small chip.

A second claim says what this is for:

> Emperor's machine code can carry a scripting language that needs no other language: no Rust, C, Python or libc, neither to run nor to build.

## The case for it

**Little has to be trusted, and it is named.** A program becomes machine code through a [translator](../src/x64.hn) that nobody has to trust. A [receiver](../src/eh01.hn) of 1,770 bytes judges the result by rules that each concern one instruction or one jump. What it accepts runs in a cell of memory behind a [gate](../src/gate.s) of 3,120 bytes. For keeping a program inside its cell, the gate and the receiver are the parts that count, and below them the kernel and the processor.

**The rules hold up.** Two receivers written in different languages gave the same verdict on 5 million altered images and on 89,653,248 combinations of prefix, operation and operands. The 143,303 forms they accept mean the same to Capstone, a disassembler that knows nothing of these rules. 1.6 million altered images that were still acceptable were run, whatever they did. None changed its code or ended the process. Twenty images made by hand attack the gate with forged addresses and lengths. They ended in their own cell.

**The machines agree.** Three million random programs gave the same output, state, steps, reason and offset in the portable machine and as machine code. A second implementation in Python agrees with the portable one, and random texts give what Python gives for the same text.

**It builds itself, and that was checked from outside.** The command is 389 KB and rebuilds itself in about a tenth of a second. The same bytes come from the portable machine and from the Python implementation. A second compiler, written separately, leads to the same compiler. Only the gate was made with another tool, an assembler.

**It is fast enough to stop thinking about it.** Whole processes, start included, in milliseconds on a shared server at 2.1 GHz:

| | words, 8 MB | CRC-32, 1 MB | fib(32) | sieve, 10 million | sort 1 million |
|---|---:|---:|---:|---:|---:|
| C, gcc -O2 | 16 | 15 | 8 | 57 | 123 |
| Humboldt | 35 | 74 | 24 | 95 | 207 |
| LuaJIT | 52 | 117 | 33 | 338 | 289 |
| Lua 5.4 | 567 | 324 | 215 | 1,061 | 731 |
| CPython | 350 | 1,194 | 281 | 1,278 | 2,309 |

A program of one line starts, runs and ends in 0.7 ms, and in 1.0 ms from its text. Lua takes 1.5 ms and Python 15.

**A page is enough.** Two fresh models, a small and a medium-sized one, got the [page](trial/PAGE.txt) and [eight tasks](trial/TASKS.md). They wrote all first attempts before running anything. On inputs they never saw, 16 of 16 were right. The tasks include an expression evaluator, a JSON lookup, CSV to JSON, and counting different words over several files.

**The chip gets the same programs.** The checker and the portable machine take 7,912 bytes on a Cortex-M4, 9,148 on a Cortex-M0+ and 9,866 on RISC-V, with about 1.8 KB of stack, no heap and no code for a panic. A heater's firmware took 37,995 altered rules and kept working.

**It does Emperor's work.** [`er01.hb`](../programs/er01.hb) decides what Emperor's type check and Splendida's agreement check decide, on every case tried. [`limit.hb`](../programs/limit.hb) writes Emperor's own `borrow.bin`. [`lines.hb`](../programs/lines.hb) starts git and reads files, the kind of script that needed Python.

## What the claim does not say

- **It does not say a program is right.** The receiver says what code can touch, not what it means.
- **It does not say this idea is new.** Software fault isolation is decades old. What is unusual is the size, and that the receiver, the translator and the compiler are programs in the language they serve.
- **It does not say Humboldt is as fast as C.** It takes 1.7 to 5 times as long here. The Lua programs are plain Lua. With typed arrays LuaJIT would do better at the sieve and the sort.
- **It does not say desktops in general.** Machine code exists for Linux on x86-64. Elsewhere there is the portable machine, which is 10 to 40 times slower and is written in Rust.

## Weakest points

1. One author wrote every implementation, the rules and the tests. They could share a mistake. No one else has read the gate.
2. Speculative execution is argued about, not tested. A guessed branch cannot form an address outside the cell. Nothing is claimed for other ways a processor can leak.
3. The power to start commands gives a program everything its user can do. The powers to read and write are limited to a folder by the kernel, version 5.6 or later.
4. The trial had one run for each model, tasks by the same author and models from one company. One program wrote 0 for an empty input. The hidden inputs had no such case, and its author found it.
5. The chips were emulated.
6. There are 75 other languages for AI models. Nobody has asked for this one yet.

## What would change the verdict

| Finding | Consequence |
|---|---|
| Code the receiver accepts that reads or writes outside its cell, or never ends | The first claim is false |
| A program that behaves differently in the portable machine and as machine code | "Unchanged" is false |
| A build from the texts that gives other bytes | The second claim is false |
| A model from another maker that cannot write programs from the page | "A model" shrinks to "these models" |
| A language with the same small trusted part, speed and size | The need is already met |
