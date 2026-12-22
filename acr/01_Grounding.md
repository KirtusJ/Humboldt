# Initial external grounding

What was believed about Humboldt before it existed, and what outside sources and measurements say about it.

## Assumptions and what became of them

| Assumption | Result | Basis |
|---|---|---|
| Bytecode can be made safe to load | Holds if a checker decides, not the format. Lua removed its checker because it could be fooled, and damaged Lua bytecode crashed in 637 of 4,104 tries here. All 106,335 one-byte changes to a WebAssembly file were refused or ran safely | [1], measured |
| A small checked machine has no rival | False. eBPF on microcontrollers takes 4.4 KB of code and 660 B of RAM. PICOBIT, wartcl and Ribbit are small too. None of them was found to combine memory safety, dynamic types, a checker on the device and a page that is enough to write it | [2] [3] [4] |
| The main rival is WebAssembly | Partly false. For scripts written by AI models it is Monty, a Python subset in Rust | [5] |
| A register machine is smaller than a stack machine | False for size, true for speed. Register code is about 25% larger and runs 47% fewer instructions in the cited study | [6] |
| A program from outside can be given a time limit cheaply | Holds if every instruction whose work grows with its input is charged for it. Ethereum had to raise such prices after an attack | [7] |
| C is being phased out | Not supported for small devices. In a report from 2026, 96% of organisations that develop with Zephyr use C. Guidance to move away from it exists and is mostly voluntary | [8] |
| Rivals built on C carry its memory errors | Supported for one. The loader of WAMR, a WebAssembly machine in C, has published memory errors reachable from a program file | [9] |
| AI models can write a language they have never seen | Outside evidence is against it for full-size languages. With documentation in the prompt, models improved only a little on Gleam and MoonBit, and most failures were syntax errors. For a language of one page it held in the [trial](trial) here | [10], measured |
| An interpreter can stand in for Emperor's machine code | False. An interpreted byte loop costs tens of nanoseconds a byte. Emperor's costs about one. Humboldt therefore becomes machine code on a desktop | measured |
| Running a tool server over standard input makes it safe | False. The MCP documentation says that a local server has the rights of whoever starts it | [11] |

## What this left open

The need Humboldt can meet is narrower than "replace scripting". It is to accept new behaviour from outside, on a small device or next to an AI model, without trusting whoever wrote it.

## Sources

1. [Removal of the Lua bytecode verifier](http://lua-users.org/lists/lua-l/2009-03/msg00039.html)
2. [Femto-containers and rBPF on microcontrollers](https://arxiv.org/pdf/2011.12047)
3. [PICOBIT](https://www.cs.tufts.edu/~nr/cs257/archive/marc-feeley/picobit.pdf)
4. [wartcl](https://docs.rs/wartcl)
5. [Monty](https://pydantic.dev/docs/monty/get-started) and [an attack on it](https://verialabs.com/blog/pwning-pydantic-monty)
6. [Shi, Gregg, Beatty and Ertl, Virtual machine showdown](https://www.usenix.org/legacy/events/vee05/full_papers/p153-yunhe.pdf)
7. [EIP-150](https://eips.ethereum.org/EIPS/eip-150)
8. [Zephyr Turns 10, Linux Foundation Research](https://zephyrproject.org/?p=24963)
9. WAMR CVE-2025-64713 and CVE-2026-54912
10. [Giagnorio, Martin-Lopez and Bavota, No Resource, No Benchmarks, No Problem?](https://arxiv.org/pdf/2606.16827)
11. [MCP security guidance](https://modelcontextprotocol.io)
