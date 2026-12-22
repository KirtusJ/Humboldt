# Grounding for Humboldt on Emperor

What was believed about building Humboldt on Emperor machine code, and what outside sources and measurements say.

| Assumption | Result | Basis |
|---|---|---|
| Emperor already has a language to build on | Partly false. ER01 fixes the shape of one kind of loop. EK01 in Huddle takes a kernel, but its receiver follows ranges of values and needs a policy for each program. Neither fits a general program, so a new profile was needed: [EH01](../docs/EH01.md) | the repositories |
| An untrusted translator with a trusted receiver is new | False. It is software fault isolation. LFI does it for ARM64 with about 7% overhead and a small trusted base, and VeriWasm checked compiled WebAssembly at Fastly | [1] [2] |
| It matters which side is trusted | Supported. Faults in a trusted compiler have let WebAssembly code out of its sandbox more than once | [3] |
| A receiver for x86-64 has to be large | False for a chosen subset. EH01 has one form for each kind of instruction, and its receiver is a Humboldt program of 1,770 bytes | measured |
| Translating at every start is too slow | False at this size. A program of 13 KB is translated in 8 ms and a small one in well under 1 ms | measured |
| Checking a name keeps a program inside its folder | False. Links and changes in between defeat it. Linux can keep a name below a folder itself since version 5.6 | [4] |
| Confinement holds for guessed execution too | Open. Speculation has broken this kind of isolation. A limit that comes from data instead of a branch is a known remedy for one form of it, and EH01's limit on addresses is of that kind. Nobody has measured it here, and other forms are not addressed | [5] [6] |
| A program that builds itself is what its text says | False on its own. Wheeler's answer is to build it a second time with a separate compiler and compare. That was done here | [7], measured |
| Few languages are made for AI models | False. A catalogue lists 75 of them. At least eleven have their own bytecode or machine. Mog shares several aims: small, embeddable, with abilities the host grants. Rattle and Millipede claim proofs down to the machine code | [8] [9] |
| Models write raw bytes as well as text | Not kept. In the first trial 22 of 28 programs were right at the first attempt, in bytes or in a listing. With a text language of one page 16 of 16 were | measured |

## What this left open

None of the 75 descriptions mentions a separate receiver that judges the machine code of every program. That is a reading of short descriptions, not of the languages.

## Sources

1. [LFI, ASPLOS 2024](https://www.scs.stanford.edu/~zyedidia/docs/papers/lfi.pdf), and [a formal check of its verifier](https://arxiv.org/abs/2508.15898)
2. [VeriWasm](https://par.nsf.gov/servlets/purl/10228509)
3. CVE-2021-32629, CVE-2023-26489 and CVE-2026-34971, all in Cranelift
4. [openat2 in the Linux manual](https://www.man7.org/linux/man-pages/man2/openat2.2.html)
5. [Practical Foundations for Software Spectre Defenses](https://arxiv.org/pdf/2105.05801)
6. [You Shall Not Bypass](https://arxiv.org/abs/1805.08506v3)
7. [Wheeler, Diverse Double-Compiling](https://dwheeler.com/trusting-trust/)
8. [agentlanguages.dev](https://agentlanguages.dev/), read in December 2026
9. [Mog](https://github.com/voltropy/mog)
