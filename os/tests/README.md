# Tests

One tool runs them all: `python3 tests/run.py list` names them, and `python3 tests/run.py desk` runs one. Each builds the system, sometimes with another program in place of the desk, starts it in QEMU, and looks at it from outside. It ends with status 0 if all was right.

They need Linux, Python 3, QEMU and OVMF (`apt install qemu-system-x86 ovmf`), and what the third column names. `HUMBOLDT` says which command builds, `OUT` where pictures and logs go.

| Test | What it does | Needs also | Last run |
|---|---|---|---|
| `start` | how long it takes to the desk | | START |
| `machines` | 26 computers: processors, memory, disks, network cards, screens, a USB keyboard. On each the desk appears, the network gets an address, and a typed command switches it off | | MACHINES |
| `desk` | random clicks, keys and moves on the desk and in all programs | Pillow | DESK |
| `attack` | a program asks every server and the kernel for nonsense, with and without rights | | ATTACK |
| `stuck` | the network hangs for ever. The desk stays usable, and the network is replaced | Pillow | STUCK |
| `late` | a disk that answers three seconds late. The desk hears the keys all the same | | LATE |
| `pages` | the page tables of every running program, read through the emulator | | PAGES |
| `shelf` | the file system against a model. The power is cut at random writes, also in the middle of a block | Rust | SHELF |
| `fat` | random orders on FAT12, FAT16 and FAT32 disks. Then `fsck` and mtools look at them | dosfstools, mtools | FAT |
| `library` | hashes, encryption, signatures, pictures and packed data against OpenSSL, Pillow and zlib | cryptography, Pillow, NumPy | LIBRARY |
| `tls` | servers that are right, and servers that are wrong: certificates that ran out, belong to another name, or lead nowhere, and answers with one bit changed | cryptography, tlslite-ng, OpenSSL | TLS |
| `lossy` | a network that loses, doubles, delays and damages packets and sends nonsense | root, for a tap device | LOSSY |
| `damaged` | damaged web pages. None may stop the program or take long | | DAMAGED |
| `itself` | the system builds itself, installs the result and starts it | mtools | ITSELF |

[`vm.py`](vm.py) can also be used alone, for example to take a picture: `python3 tests/vm.py humboldt.img "r:ready after" k:meta_l w1 s:list`.

`python3 tests/sources.py` brings the list of sources at the end of `system.txt` up to date.

## What they do not show

All of this ran in QEMU without help from the processor. Caches, timing and devices behave more simply there than in a real computer. The author of the system wrote the tests too. The network's certificates were tested against servers made for it, not against real sites.
