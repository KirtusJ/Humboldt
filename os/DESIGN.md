# Design

What Humboldt OS is made of, why it is made that way, and what others found who tried the same. Where an outside source decided something, it is named. The last part says what was left out.

## What it had to do

1. Everything above the assembler is written in Humboldt: kernel, drivers, file system, network, letters, windows and programs. No C, no Rust, no library from elsewhere.
2. The rules of Emperor's machine code hold everywhere. No code runs before a receiver has judged its bytes, and the kernel is no exception.
3. A program can do nothing it was not given the right to do.
4. A mistake in one part does not take the others with it.
5. It can be used: a desk, files that last, a network, a web reader, an editor, and a way to change the system from within.

## The layers

| | Runs as | Size | Has to be trusted for |
|---|---|---:|---|
| [Gate](gate/gate.s) | ring 0 | 11 KB of assembler, 2,208 lines | keeping programs apart |
| [Receiver](../src/eh02.hn) | ring 3, a Humboldt program | 1,432 bytes | the first of two walls |
| [Kernel](programs/kernel.txt) | ring 3, a Humboldt program | 8,870 bytes, 1,114 lines | who may do what |
| [Drivers](programs/disk.txt) for disks, cards and USB | ring 3 | 16 KB | everything their device can write to |
| Files, network, screen, desk and four smaller ones | ring 3 | 62 KB | their own task |
| Everything else | ring 3 | 156 KB | nothing |

The sizes from the second row on are those of Humboldt programs, before they become machine code. All 25 programs together have 242 KB, and 2.7 MB as machine code. The file that UEFI starts has 4.9 MB. It also holds the letters, the compiler, and all sources.

## Decisions

### Two walls around every program

The receiver accepts only code that cannot form an address outside its cell. The page tables forbid the same once more. Google's Native Client also had two: an inner one for the instructions, and an outer one that let only certain system calls through [1]. Microsoft's Singularity could do without the hardware's wall and measured its price: up to a third more time in its tests, against less than 5% for isolation by software [2]. Here this price is paid. If one wall has a hole, the other is there, and every review of Humboldt so far found a serious mistake somewhere, though none in the receiver.

The gate is the only code with the rights of the processor. It copies nothing that the kernel did not ask for, no page can be written and run, and it never runs code of a program with its own rights (SMEP, NX, WP). Its own code cannot be changed after the start.

### The kernel has no rights of the processor

The kernel is an ordinary Humboldt program in cell 0. It decides, and the gate carries out. Verve showed that a small lower layer in assembler and a kernel in a safe language can work, and there every instruction except the boot loader was proven to be memory-safe [3]. Nothing is proven here. The gate was read and tested.

A mistake in the kernel can hand a right to the wrong program, or stop the machine. It cannot write outside the kernel's own memory except through orders the gate checks.

### Servers and messages

Programs ask servers by one kind of call with up to three values, and wait for the answer. Bytes are copied. Large things, such as the picture in a window, lie in sheets of memory that both sides see, and a sheet can be lent so that the other side can only read it.

### What stops is started again

The program [`start`](programs/start.txt) starts the servers, starts one again if it stops, and replaces one that has not waited for a message for 30 seconds. MINIX 3 does this with its drivers [4]. Its authors put more than two million faults into drivers and found that the system survived thousands of their crashes [5].

This does not save what was under way. A connection is lost if the network is started again. Others found that this loss, more than the crash, is the hard part, and kept the state of clients apart from the server for it [6]. Here only the file system does: whatever it has confirmed is on the disk.

### Rights are given at the start

A program gets its rights when it is started, and never more than whoever starts it has. Opening a file through the desk gives the right to that one file. The desk's own window looks through the folders, so a program that opens files does not have to see them.

### Drivers are trusted

A driver can tell its device to write anywhere in memory. Only an IOMMU could forbid that, as the work on untrusted drivers for Linux shows [7]. The gate does not set one up. So a mistake in a driver, or a device that means harm, can break everything, although the driver itself cannot.

### Files are whole or not there

The file system writes new contents beside the old ones, and one block decides which of the two counts. After a power cut there is the old file or the new one. A test cuts the power at every write, also in the middle of a block, and compares what is left with a model.

### The web as text

The web reader lays pages out as text. It runs no programs and knows no style sheets. A complete browser is a larger task than the rest of the system together. SerenityOS, which has written its own for years, was called usable and stable in an emulator by a tester in 2023, and still not a system for every day [8]. Here, reading works. Services that are programs in a page do not.

TLS 1.3 follows [RFC 9846](https://www.rfc-editor.org/rfc/rfc9846.txt), which replaced RFC 8446 in July 2026. Its section 9.1 demands AES-128-GCM and an exchange of keys with P-256, and recommends ChaCha20-Poly1305 and X25519. All four are here. The recommended ones are offered first, because they are faster without help from the processor. AES works without tables, after Boyar, Peralta and Pornin, so its time does not depend on the key. The multiplication with P-256 does depend on it, and that key is used for one connection only.

### It can change itself

The sources lie in `/system`. `build` compiles them, and what comes out is the same file, byte for byte, as when the `humboldt` command builds it on Linux or Windows. `boot` installs it and keeps the one before. Only the gate needs a tool from outside.

### Time and memory

Every program counts its steps, so none can hold the processor. There are four levels, and a program that computes without waiting for long is served last. The desk is there 4 to 5.5 seconds after the gate opens, in an emulator without help from the processor. After the start all programs together use about 50 MB, most of it for the pictures of the screen.

## What was left out, and why

| | Reason |
|---|---|
| More than one core | The gate would need locks, and every rule about who sees what would need another look |
| SMAP | The gate reads the memory of programs in many places. Each would have to say so |
| Sound, Wi-Fi, sleep | Each needs drivers that an emulator does not test well |
| Encryption of the disk | It protects against a real danger for laptops, and belongs in a next version |
| A size like that of KolibriOS | [KolibriOS](https://wiki.kolibrios.org) fits on a floppy disk, with a kernel below 100 KB. It is written in assembler as a whole, and its programs trust each other more. Machine code from Humboldt has about 11 bytes for each byte of a program |

## Sources

1. Emamdoost and McCamant, [The Effect of Instruction Padding on SFI Overhead](https://arxiv.org/pdf/1803.00169), 2018, which describes Native Client
2. Aiken and others, [Deconstructing Process Isolation](https://www.microsoft.com/en-us/research/?p=153488), 2006
3. Yang and Hawblitzel, [Safe to the Last Instruction](https://www.microsoft.com/en-us/research/?p=159433), PLDI 2010
4. Herder and others, [on the reincarnation server of MINIX 3](https://minix3.org/docs/jorrit-herder/eurosys-aw06-abstract.pdf), 2006
5. Tanenbaum and others, [MINIX 3: status report and current research](https://download.vusec.net/papers/login-2010.pdf), 2010
6. David and others, [CuriOS](https://www.usenix.org/event/osdi08/tech/full_papers/david/david.pdf), OSDI 2008
7. Boyd-Wickizer and Zeldovich, [Tolerating Malicious Device Drivers in Linux](https://pdos.csail.mit.edu/papers/sud%3Ausenix10.pdf), USENIX 2010
8. Jenny List, [SerenityOS, and in particular Ladybird](https://hackaday.com/2023/10/10/jennys-daily-drivers-serenityos-and-in-particular-ladybird), 2023
