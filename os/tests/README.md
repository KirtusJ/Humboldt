# Tests

One tool runs them all: `python3 tests/run.py list` names them, and `python3 tests/run.py desk` runs one. Each builds the system, sometimes with another program in place of the desk, starts it in QEMU, and looks at it from outside. It ends with status 0 if all was right.

[GitHub's machines](../../.github/workflows/check.yml) run most of them after every change, and compare the system built on Linux with the one built on Windows by their checksum in the log.

They need Linux, Python 3, QEMU and OVMF (`apt install qemu-system-x86 ovmf`), and what the third column names. `HUMBOLDT` says which command builds, `OUT` where pictures and logs go.

| Test | What it does | Needs also | Last run |
|---|---|---|---|
| `start` | how long it takes to the desk | | between 4 and 5.5 seconds here, 2.9 on a machine of GitHub |
| `machines` | 26 computers: processors, memory, disks, network cards, screens, a USB keyboard. On each the desk appears, the network gets an address, and a typed command switches it off | | all 26 |
| `desk` | random clicks, keys and moves on the desk and in all programs | Pillow | 15 rounds of 600 actions, nothing stopped |
| `attack` | a program asks every server and the kernel for nonsense, with and without rights | | 120 rounds of 1,500 requests. No server stopped |
| `stuck` | the network hangs for ever. The desk stays usable, and the network is replaced | Pillow | replaced after 30 seconds |
| `late` | a disk that answers three seconds late. The desk hears the keys all the same | | right |
| `wheel` | the wheel of an old mouse | Pillow | right |
| `pages` | the memory of the whole computer, taken at 12 moments. The page tables of every program are followed as the processor would | GNU binutils | up to 24 programs. No page was writable and executable, nothing of the gate and no page table was open, and only lent pages were seen by two |
| `shelf` | the file system against a model. The power is cut at random writes, also in the middle of a block | Rust | 1,500 disks, 885,822 orders, 3,326 power cuts, no difference |
| `fat` | random orders on FAT12, FAT16 and FAT32 disks. Then `fsck` and mtools look at them | dosfstools, mtools | 24 rounds on four disks, about 28,000 orders, no difference |
| `library` | hashes, encryption, signatures, pictures and packed data against OpenSSL, Pillow and zlib | cryptography, Pillow, NumPy | all equal |
| `tls` | servers that are right, and servers that are wrong: certificates that ran out, belong to another name, or lead nowhere, and answers with one bit changed | cryptography, tlslite-ng, OpenSSL | 30 addresses and 60 changed answers, all as they should be |
| `lossy` | a network that loses, doubles, delays and damages packets and sends nonsense | root, for a tap device | 30 transfers with up to 5% loss, all whole |
| `damaged` | damaged web pages. None may stop the program or take long | | 825 pages, the longest took 0.16 seconds |
| `itself` | the system builds itself, installs the result and starts it | mtools | 4,894,720 bytes, the same |

[`vm.py`](vm.py) can also be used alone, for example to take a picture: `python3 tests/vm.py humboldt.img "r:ready after" k:meta_l w1 s:list`.

`python3 tests/sources.py` brings the list of sources at the end of `system.txt` up to date.

## What they do not show

All of this ran in QEMU without help from the processor. Caches, timing and devices behave more simply there than in a real computer. The author of the system wrote the tests too. The network's certificates were tested against servers made for it, not against real sites.

## What they found

The tests were worth their time. Among other things they found that

- the kernel answered a server twice if the one who asked had ended in the same moment,
- a program that slept could lose a message that came meanwhile. On a slow disk the desk then heard no key any more. This showed only on GitHub's machines, once in about twenty starts. `late` makes it happen every time,
- the wheel of an old mouse was taken for clicks. No test noticed, and a film of the system in use did,
- a full disk could not be emptied, because its table needed new room to become smaller,
- a shadow at the edge of the screen took a loop of four billion steps,
- a connection stood still after losses, because only one gap in the data was remembered.
