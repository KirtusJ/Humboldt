# Humboldt OS

An operating system for x86-64 computers with a desk, windows, a network and a web reader. All of it is written in [Humboldt](../README.md), from the kernel to the letters on the screen, except a gate of 11 KB in assembler. No program enters the processor before a receiver has judged its machine code.

![Three windows on a map of Chimborazo: a text editor with a small program, a terminal, and the guide](desk.jpg)

This is a first alpha. It was tested in emulated computers only, never on a real one. [What is missing](#what-is-missing) says what that and other gaps mean for daily use.

## Try it

You need [QEMU](https://www.qemu.org/download/). On Debian and Ubuntu: `apt install qemu-system-x86 ovmf`.

```sh
sh os/run.sh         # Linux
os\run.cmd           # Windows
```

The first start builds the system with the `humboldt` command of this repository, which takes about ten seconds and needs no other tool. After that the desk appears within seconds. Press the Windows or command key, type `guide`, and press Enter.

## What it can do

| | |
|---|---|
| Desk | windows that move, snap and hide, a list of programs, light and dark, keyboard layouts for the US, Great Britain and Germany |
| Programs | terminal, files, text editor, web, pictures, drawing, calculator, clock, a game, system monitor, settings, guide |
| Files | a file system of its own that survives a power cut at any moment. FAT12, FAT16 and FAT32 on sticks and disks, with long names |
| Web | pages as text with headings, lists, tables, pictures and forms, over HTTP/1.1 and TLS 1.3 |
| Programming | the compiler, the translator and the receiver are part of the system. Write a program in Text and press Run |
| Itself | `build` makes the whole system from its own sources, byte for byte the same as outside. `boot` installs it |
| Computers | UEFI. Disks on NVMe, AHCI, USB and virtio. Network cards e1000, e1000e and virtio. Keyboards and mice on PS/2 and USB, also behind hubs |

## How it is made

```mermaid
flowchart TB
  subgraph programs["programs, each in memory of its own"]
    A["terminal, web, text ..."]
    D["desk"]
    S["screen"]
    F["files"]
    N["net"]
    H["disk, card, USB"]
  end
  A --> D & S & F & N
  F --> H
  N --> H
  K["kernel, a Humboldt program without the rights of the processor"]
  G["gate, 11 KB of assembler"]
  programs --> K --> G
```

A program can do nothing but calculate with its inputs. Everything else is a right it was given when it was started: to ask a certain server, to read one folder, to log. [`apps.txt`](assets/apps.txt) lists the rights of every program in the list. The text editor, for example, can touch only the file it was opened with, or one that you choose in the window of the desk.

A server that stops or hangs is started again, and the rest goes on.

[Design and its reasons](DESIGN.md) · [The case for it, and its weak points](STEELMAN.md) · [Tests](tests/README.md)

## What is missing

- **A test on a real computer.** 26 emulated ones start it, with different processors, disks, cards, screens and amounts of memory, but real hardware has quirks that QEMU does not show. Start it from a USB stick, and only on a computer whose disks you could lose: it writes to a disk only if that disk carries its own mark, but it has not been proven there.
- Wi-Fi, sound, sleep, printing, encryption of the disk, and more than one processor core
- JavaScript and style sheets in pages. A page that is nothing but a program stays empty
- Secure Boot, which has to be off
- Protection from a device that misbehaves. A driver can only be trusted, since nothing limits which memory its device writes to

So it can be a place to read, write, calculate and program, and it is not a replacement for the system you use now.

## Build it by hand

```sh
cd os
../humboldt run build.txt system.txt --read . --allow programs --allow log --memory 2000000000 --steps 1000000000000 --output humboldt.img
```

`humboldt.img` is a disk with 130 MiB. To write it to a stick, use a tool for disk images. Everything on the stick is lost. With `=efi` as a second input you get only the file for `EFI/BOOT/BOOTX64.EFI`.

The gate is the one part that needs another tool. [`gate/build.sh`](gate/build.sh) makes [`gate.bin`](gate/gate.bin) from [`gate.s`](gate/gate.s) with GNU binutils.

The letters, the list of authorities for the web and the AES of BearSSL come from others. [Notices](NOTICES.md) names them and their licenses. Everything else is under the [license of Humboldt](../LICENSE).
