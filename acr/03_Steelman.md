# Steelman

The best case for Humboldt 0.5, as its author would make it. Reviews of version [0.2](04_Reviews.md) and [0.3](05_Review_of_0.3.md) broke parts of the first cases. What they broke is repaired here or no longer claimed.

## The claim

> A model can write a program from one page, and a computer can run it as machine code without trusting the model, the compiler or the translator. The same program runs unchanged on a small chip.

A second claim says what this is for:

> Emperor's machine code can carry a scripting language that needs no other language: no Rust, C, Python or C library, neither to run nor to build, on Linux and on Windows.

## The case for it

**Little has to be trusted, and it is named.** A program becomes machine code through a [translator](../src/x64.hn) that nobody has to trust. A [receiver](../src/eh02.hn) of 1,429 bytes judges the result by rules that each concern one instruction or one jump. What it accepts runs in a cell of memory behind a [gate](../src/gate.s) of 4,772 bytes on Linux and 5,984 on Windows. For keeping a program inside its cell, the gate and the receiver are the parts that count, and below them the system and the processor.

This is worth more than it sounds. In October 2026 two mistakes in the compiler of Wasmtime became known that could let programs out of their sandbox [1]. Humboldt's translator can make the same kind of mistake, and the receiver then refuses its code.

**On Linux there is a second wall.** If the gate has a hole, the kernel still ends the process for anything the gate has no need for, and keeps every file outside the given folders closed. A test makes the running process ask for such things: 77 requests were answered as they should be. The test exists because the first form of this wall had a gap that nobody had looked for.

**A step is bounded work.** Every loop and call counts, no way through a function runs more than 32,000 bytes without counting, so N steps are at most about 2 N times that, and a power costs by the size of what it is handed and gives. Version 0.2 lacked the last two and could lose count below zero. Counting is hard to get right: Wasmtime had a mistake of the same kind this year [2], and had to add a cost for what programs hand to their host [3].

**The rules hold up.** Two receivers written in different languages gave the same verdict on 5 million altered images and on 89,653,248 combinations of prefix, operation and operands. The 143,303 forms they accept mean the same to Capstone, a disassembler that knows nothing of these rules. 1.6 million altered images that were still acceptable were run, whatever they did. None changed its code or ended the process. A third method agrees on how far code runs without counting. The audit read both receivers line by line and found nothing.

**The machines agree.** Three million random programs gave the same output, state, steps, reason and offset in the portable machine and as machine code. So did every instruction with 39 values for each operand, 1,287,702 cases. A second implementation in Python agrees with the portable one, and random texts give what Python gives for the same text.

**The tests would notice.** All 61 deliberate faults in the gate, the receiver, the translator, the compiler, the command and the portable machine are noticed by a test, among them most of those the reviews found. 271 small random changes found 13 gaps in the tests, which are closed since. Artificial faults are a common way to judge tests. In a study at Google they went along with 70% of the serious real ones [4].

**It builds itself, and that was checked from outside.** The command rebuilds itself in a twentieth of a second, and the Windows version too. The same bytes come from the portable machine and from the Python implementation. A second compiler, written separately, leads to the same compiler. Only the gate was made with another tool, an assembler. The second review repeated this for version 0.2.

**It runs on two systems.** On GitHub's machines with Ubuntu 26.04 and Windows Server 2025 the command passes the attacks on its gate, 2,191 and 2,210 uses, 20,026 damaged messages on each, and the calls of the official MCP client. The Windows command builds the Linux one, and the other way round.

**It is quick.** Whole processes, start included, in milliseconds on a shared server at 2.1 GHz. Medians of 11 runs in random order:

| | start and end | words, 8 MB | CRC-32, 8 MB | fib(32) | sieve, 10 million | sort 1 million |
|---|---:|---:|---:|---:|---:|---:|
| C, gcc -O2 | 1.4 | 13 | 29 | 5.4 | 52 | 104 |
| Humboldt, program | 1.3 | 23 | 45 | 17 | 77 | 164 |
| Humboldt, from its text | 1.6 | 23 | 45 | 18 | 78 | 163 |
| LuaJIT | 1.9 | 50 | 52 | 27 | 333 | 221 |
| Lua | 2.1 | 328 | 330 | 136 | 942 | 642 |
| Python, the same loops | 15 | 298 | 808 | 263 | 953 | 2,462 |
| Python, with its libraries | 15 | 117 | 22 | 265 | 76 | 645 |

Against the same loops in an interpreter this is a large gain. Python's libraries are written in C, and where one fits the task it can be faster than Humboldt, as for CRC-32. Nothing here says that Humboldt is faster than Python at a task somebody would solve with a library.

**A page is enough.** Two fresh models, a small and a medium-sized one, got the [page](trial/PAGE.txt) and [eight tasks](trial/TASKS.md). They wrote all first attempts before running anything. On inputs they never saw, 16 of 16 were right. The tasks include an expression evaluator, a JSON lookup, CSV to JSON, and counting different words over several files. In the second review its two AI reviewers, Tern and Fennel, wrote one more program each from the page. Both were right on all 7,687 inputs.

**The chip gets the same programs.** The checker and the portable machine take 8,326 bytes on a Cortex-M4, 9,732 on a Cortex-M0+ and 10,682 on RISC-V, with 1.8 to 2.4 KB of stack, no heap and no code for a panic. That is up to a tenth more than in version 0.2, for programs that are 18% smaller. A heater's firmware took 30,855 altered rules and kept working.

**It carries an operating system.** [Humboldt OS](https://github.com/KirtusJ/Humboldt-OS) is a kernel, drivers, a file system, a network with TLS 1.3, a desk with windows and a dozen programs, all written in Humboldt for this version. It was the hardest use so far, and it changed the language: libraries that use libraries, and the receiver now stands between the kernel and the processor. It has a case and weak points of its own.

**It does Emperor's work, and some of the work around it.** [`er01.hb`](../programs/er01.hb) decides what Emperor's type check and Splendida's agreement check decide, on 414,353 cases. [`limit.hb`](../programs/limit.hb) writes Emperor's own `borrow.bin`. [`sums.hb`](../programs/sums.hb) checks the published checksums of Huddle, Breakwater and Phobos Club, 539 files, in 1,229 bytes and without Python or `sha256sum`. [`lines.hb`](../programs/lines.hb) starts git and reads files.

## What the claim does not say

- **It does not say a program is right.** The receiver says what code can touch, not what it means. Emperor's own profiles say more, about less.
- **It does not say this idea is new.** Software fault isolation is decades old. What is unusual is the size, and that the receiver, the translator and the compiler are programs in the language they serve.
- **It does not say Humboldt is as fast as C.** It takes 1.5 to 3 times as long here. The Lua programs are plain Lua. With typed arrays LuaJIT would do better at the sieve and the sort.
- **It does not say every desktop.** Machine code exists for x86-64 on Linux and Windows. Elsewhere there is the portable machine, which took 11 to 23 times as long here and is written in Rust.

## Weakest points

1. One author wrote every implementation, the rules and the tests. They could share a mistake, and once they did: three machines agreed on a wrong rule about memory in version 0.3 until a review read it. Each review so far has found something serious, so another may too.
2. Speculative execution is argued about, not tested. A guessed branch cannot form an address outside the cell. Nothing is claimed for other ways a processor can leak.
3. The power to start commands gives a program everything its user can do. The powers to read and write are limited to a folder by the system.
4. The second wall exists on Linux only. It is off for programs that may start commands.
5. The trial had one run for each model, tasks by the same author and models from one company. Its first inputs are lost, because they depended on Python's hash seed. The programs were scored again on new ones.
6. The chips were emulated.
7. There are 75 other languages for AI models. Nobody has asked for this one yet.

## What would change the verdict

| Finding | Consequence |
|---|---|
| Code the receiver accepts that reads or writes outside its cell, or never ends | The first claim is false |
| A program that behaves differently in the portable machine and as machine code | "Unchanged" is false |
| A build from the texts that gives other bytes | The second claim is false |
| A model from another maker that cannot write programs from the page | "A model" shrinks to "these models" |
| A language with the same small trusted part, speed and size | The need is already met |

In version 0.2 the first two rows had happened: F1 and F7 for "never ends", F5 for the second. In version 0.3 a program could give up an object that was still in use, and read what came after it. That was H1. It stayed in its cell, but its answer was wrong.

## Sources

1. [Two critical Wasmtime flaws, October 2026](https://thehackernews.com/2026/10/two-critical-wasmtime-flaws-could-let.html), CVE-2026-115889 and CVE-2026-115893
2. [CVE-2026-115390](https://security-tracker.debian.org/tracker/CVE-2026-115390), steps set back after a call
3. [CVE-2026-27204](https://osv.dev/vulnerability/GHSA-852m-cvvp-9p4w), "hostcall fuel"
4. [Petrović, Ivanković, Fraser and Just, Does mutation testing improve testing practices?](https://arxiv.org/abs/2103.07189)
