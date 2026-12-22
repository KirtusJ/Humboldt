# Grounding for Humboldt on Emperor

What was believed about building Humboldt on Emperor machine code, and what outside sources and measurements say.

| Assumption | Result | Basis |
|---|---|---|
| Emperor already has a language to build on | Partly false. ER01 fixes the shape of one kind of loop. EK01 in Huddle takes a kernel, but its receiver follows ranges of values and needs a policy for each program. Neither fits a general program, so a new profile was needed. It is now [EH02](../docs/EH02.md) | the repositories |
| An untrusted translator with a trusted receiver is new | False. It is software fault isolation. LFI does it for ARM64 with about 7% overhead and a small trusted base, and VeriWasm checked compiled WebAssembly at Fastly | [1] [2] |
| It matters which side is trusted | Supported. Faults in a trusted compiler have let WebAssembly code out of its sandbox more than once | [3] |
| A receiver for x86-64 has to be large | False for a chosen subset. The profile has one form for each kind of instruction, and its receiver is a Humboldt program of 1,432 bytes | measured |
| Translating at every start is too slow | False at this size. A program of 13 KB is translated in 8 ms and a small one in well under 1 ms | measured |
| Checking a name keeps a program inside its folder | False. Links and changes in between defeat it. Linux can keep a name below a folder itself since version 5.6 | [4] |
| Confinement holds for guessed execution too | Open. Speculation has broken this kind of isolation. A limit that comes from data instead of a branch is a known remedy for one form of it, and this profile's limit on addresses is of that kind. Nobody has measured it here, and other forms are not addressed | [5] [6] |
| A program that builds itself is what its text says | False on its own. Wheeler's answer is to build it a second time with a separate compiler and compare. That was done here | [7], measured |
| Few languages are made for AI models | False. A catalogue lists 75 of them. At least eleven have their own bytecode or machine. Mog shares several aims: small, embeddable, with abilities the host grants. Rattle and Millipede claim proofs down to the machine code | [8] [9] |
| Models write raw bytes as well as text | Not kept. In the first trial 22 of 28 programs were right at the first attempt, in bytes or in a listing. With a text language of one page 16 of 16 were | measured |

## Added for version 0.3

Read after the [reviews](04_Reviews.md), before the repairs.

| Question | Result | Basis |
|---|---|---|
| Is losing count of steps an odd mistake? | No. Wasmtime set its count of "fuel" back after some calls, in versions 47 and 49, found in 2026 | [10] |
| Must work outside the program be counted too? | Yes. In early 2026 Wasmtime limited how many bytes a program can hand to its host in one call, because without a limit it could exhaust the host | [11] |
| Is it still worth distrusting the translator? | Yes. Two more mistakes in Cranelift, published in October 2026, could let a program out of its sandbox | [12] |
| Is one wall enough? | gVisor puts a filter of the kernel around its own process, as a second one. Humboldt does the same on Linux since this version. A filter sees only numbers and not names, so files need Landlock, which limits a process to given folders | [13] [17] |
| Can a name be kept in a folder on Windows? | The kernel can open a name below a folder and refuse every link on the way. Go plans the same for its `os.Root` | [14] |
| Is it safe to start any command on Windows with given words? | Not if it is a batch file. `cmd.exe` reads its words by other rules, and several languages had this hole. Humboldt refuses `.bat` and `.cmd` | [15] |
| Do deliberate faults say something about tests? | Yes, within limits. In a study at Google they went along with 70% of the serious real faults | [16] |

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
10. [CVE-2026-115390](https://security-tracker.debian.org/tracker/CVE-2026-115390)
11. [CVE-2026-27204](https://osv.dev/vulnerability/GHSA-852m-cvvp-9p4w)
12. CVE-2026-115889 and CVE-2026-115893, [reported in October 2026](https://thehackernews.com/2026/10/two-critical-wasmtime-flaws-could-let.html)
13. [gVisor on seccomp](https://gvisor.dev/blog/2024/02/01/seccomp)
14. [Go issue 73080](https://github.com/golang/go/issues/73080)
15. [CERT, VU#123335](https://kb.cert.org/vuls/id/123335)
16. [Does mutation testing improve testing practices?](https://arxiv.org/abs/2103.07189)
17. [Landlock in the Linux documentation](https://docs.kernel.org/userspace-api/landlock.html)
