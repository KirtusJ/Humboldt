# Steelman of Humboldt OS

The best case for Humboldt OS 0.1, as its author would make it, with the places where it is weakest. It belongs to the construction stage of an [Adversarial Claim Review](https://github.com/KirtusJ/acr-protocol), like [the one for Humboldt](../acr/03_Steelman.md). No strawman and no demolition have been made yet.

## The claim

> A small language made for programs that machines write can carry a whole operating system, from the kernel to a web reader. What has to be trusted to keep its programs apart is 11 KB of assembler and 1.4 KB of receiver.

A second claim says what this is good for:

> One person can read, change and rebuild all of it from within the running system, in a minute, with no tool from elsewhere.

## The case for it

**It is all there, and it is small.** Kernel, drivers for three kinds of disks, USB with hubs, three network cards, a file system that survives power cuts, FAT, TCP/IP, TLS 1.3, a web reader, letters drawn from their outlines, windows, twelve programs. That is about 16,000 lines of Humboldt, 242 KB as programs. The gate below has 2,208 lines.

**The rules hold for the kernel too.** The kernel, the drivers and the servers run without the rights of the processor, as code the receiver accepted. A test took the memory of the whole computer at 12 moments, with up to 24 programs, and followed all page tables: no page could be written and run, nothing of the gate and no page table was open to a program, and memory seen by two was only what had been lent.

**Programs that misbehave stay alone.** A program asked the kernel and every server for nonsense, 1,500 times in each of 120 rounds, with different rights. No server stopped, and no file outside its folder changed. When the network hangs for ever, the desk stays usable and the network is replaced after 30 seconds. These tests [found real mistakes](tests/README.md#what-they-found), among them one in the kernel. They are repaired.

**A power cut leaves the old file or the new one.** A test did 885,822 random things on 1,500 small disks and cut the power 3,326 times, also in the middle of a block. Each time the disk held what a model says it should. Once a file is confirmed, it stays.

**It speaks to the world as it should.** The secure connection accepted all twelve right servers and refused all wrong ones: certificates that had run out, were not valid yet, belonged to another name or led nowhere. It never took an answer with a changed bit, in 60 tries. Over a network that lost up to 5% of all packets and damaged others, every transfer arrived whole. On FAT disks, Linux's own tools found every file where the script had put it, and nothing to repair.

**It rebuilds itself.** The system compiled its own sources, and the file was the same, byte for byte, as the one made on Linux. GitHub's Linux and Windows machines build the same file too. The new system was installed with one command, and it started.

**It starts on different computers, as far as an emulator can tell.** 26 combinations of processor, memory, disk, card, screen and keyboard all came to the desk, got an address, and obeyed a typed command.

**It is fast enough to use.** In an emulator without help from the processor, the desk is there after 4 to 5.5 seconds on a shared server, and after 2.9 on a machine of GitHub.

## What the claim does not say

- **It does not say it can replace the system you use.** It has no programs from elsewhere, no sound, no Wi-Fi, and its web reader runs no programs. It can be used daily by somebody who wants to write, read and program in it.
- **It does not say it is proven.** Verve proved each of its instructions safe. The gate here is only tested and read.
- **It does not say it is the smallest.** KolibriOS does more in less space, in assembler.
- **It does not say drivers are harmless.** Their devices can write anywhere in memory.
- **It does not say no other language was used.** The tests are in Python and Rust, the gate is put together by GNU's assembler, and QEMU and its firmware are written in C.

## Weakest points

1. It has never run on a real computer.
2. One author made the system, the rules and the tests, within days. Each review of Humboldt found something serious, so a review of this will too.
3. The gate runs with all rights. A mistake there can undo everything. It has no SMAP, so it could be led to read a program's memory by a wrong address without a stop.
4. The kernel's own decisions about rights have no second check.
5. The certificates of real web sites were not checked in a test, only ones made for it. Length of the path, use of a key, limits on names and withdrawn certificates are not looked at.
6. After a server is started again, its clients lose what they had there.
7. A program can use up some things that all share, for example the 31 places for letters of a certain size.
8. Speculative execution is not dealt with beyond what the receiver's rules give.

## What would change the verdict

| Finding | Consequence |
|---|---|
| A program that reads or writes memory it was not given | The first claim is false |
| A program that gets a right nobody gave it | The first claim is false |
| A build inside that differs from the one outside | The second claim is false |
| An ordinary computer it does not start on | "Computers" shrinks to "these emulated ones" |
| A smaller system with the same walls and the same uses | The size is no argument |

[Design](DESIGN.md) names the outside sources. [Tests](tests/README.md) says how each number was measured.
