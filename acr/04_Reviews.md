# Reviews of version 0.2

Two reviews looked at version 0.2, commit `1cce17e`. This page says for each finding whether it held when it was tried here, and what changed in version 0.3. It belongs to the construction of the Steelman. It is not the adversarial stage, and it certifies nothing.

- **The audit** covers Emperor, Humboldt and three operating systems. Its report does not name its author. What it says about the other repositories is not treated here.
- **The second review** is an Adversarial Claim Review of Humboldt beside CPython, with Tern and Fennel as named reviewers. It came with programs, logs and checksums. All checksums fit, and its counts could be derived again from its logs.

"Tried" means that the fault was produced here on version 0.2 with a program or an input. "Read" means that the code shows it but nobody made it happen.

## The audit

| | Finding | Held | Change |
|---|---|---|---|
| F1 | A program that starts others can get past the limit of steps, because the count can fall below zero | Tried. A limit of 200,000 was passed 1,500 times over | Below zero counts as none left. A started program never gets more than is left |
| F2 | Parts of the command that are not code can be started without the receiver | Tried | Only the four parts that are code can be named |
| F3 | A client of the tool server can raise the limit of steps | Tried | It can only lower it |
| F4 | Damaged JSON or very large output ends the tool server, and an id comes back unchecked | Tried, both | Every message is checked as JSON before anything reads it. Results end after a million bytes. Each id is a checked value |
| F5 | The two checkers disagree on a program with 256 functions and 65,536 places for blocks | Tried, with the same 1,034 bytes and the same offset | Blocks have no numbers any more. The largest programs the new format allows are now a test |
| F6 | A started program can get more memory, depth and output than its starter has | Tried, 1 GB instead of 1 MB | Each limit is at most that of its starter |
| F7 | Code can run far without counting, and use powers without counting | Tried, 5 million additions at 0 steps | At most 32,000 bytes of code between two counts. The gate counts every use of a power, by its size |
| F8 | `write` empties a file before it looks at its second value. Starting a command leaks on some errors | First part tried, second read | Both values are looked at first. Each error has its way out |
| F9 | The portable machine hands over output it has no steps for | Tried | It counts first |
| F10 | Nine smaller points | Eight hold | The empty name after `--allow`, `serve =TEXT`, the stack flag, a fixed address, a missing host in the C interface, a sum that could wrap, old code left behind, and the test program outside Linux are repaired. Leaving a signal handler by a jump is allowed on Linux and stays |

## The second review

| Finding | Held | Change |
|---|---|---|
| Three tests can pass without having tested: the second implementation, the speed comparison and the scoring of the trial | Tried, all three | A test counts what it checked and fails below its known number. All refuse to run without assertions. [`faults.py`](../tests/faults.py) puts faults into Humboldt and fails if no test notices |
| The hidden inputs of two tasks depend on Python's hash seed | Tried | Sorted, and called the second edition. [`INPUTS.txt`](trial/INPUTS.txt) has a checksum for each task. The first edition's inputs are lost |
| The example on the page names bytes that do not occur | Tried | It stops when none are left, and says how it treats equal counts |
| A missing brace is reported at another place, as an unknown function | Tried | The compiler looks at all brackets first and names the line of the one that is open |
| `rows` counts some files unlike Python's `csv` | Tried | It follows Python's rules. 5,000 random texts agree |
| `crc32` works bit by bit, and a table is about six times as fast | Tried | It uses a table, after the idea of the review |
| Python's own libraries beat Humboldt at CRC-32, so no general claim about speed is justified | Tried | The comparison shows Python's loops and its libraries as separate rows. The claim is gone |
| Times leave out Humboldt's compiler | Read | A row from text to result is there |
| One first attempt of the trial fails on an empty input, so 15 of 16 are right | Tried | The input is part of the second edition. The cause was a surprising rule: a program that wrote nothing showed its answer 0. A program with `put` does not show its answer any more. With that rule all 16 pass |

The review also had two new programs written from the page by its two reviewers. Both give the right answer on all of its 7,687 inputs with version 0.3 too. They now take 233 and 184 bytes, before that 256 and 207.

## Found here while checking

| | Finding | Change |
|---|---|---|
| G1 | A program could read the output and state that an earlier program's child had left in the next cell. Tried, through the tool server | A cell is closed until its present owner has prepared it |
| G2 | `serve` slowed down with the square of its input, and could lose some if more than 16 MiB came at once. The first was measured, the second read | A reader with steady speed that loses nothing |
| G3 | A message of the compiler could cut a character in two and make the reply of the tool server invalid | Messages keep characters whole. Replies are always valid UTF-8 |
| G4 | A zero byte in a file name hid what followed it | Refused |
| G5 | The answer of a program that writes nothing appeared as its output | See the last row above |

Two more were in new parts of version 0.3 and never in a published version. The first form of the second wall left one way to open files, and with a folder given it left all of them. And when the kernel ended the process, a copy of its memory went to a file, or on Ubuntu to a program that collects such copies, which took minutes. A test on a real Ubuntu machine showed that.

## What the reviews could not find

Neither found a program that leaves its cell, an instruction the receivers judge wrongly, or a difference between the two receivers. The audit read the receivers line by line. This is worth something, and it is not proof. Both reviews were made with AI models, as Humboldt was.

Most findings were in the gate and the command, the parts that no test compared with anything. The checkers and the machines, which always had a second implementation to disagree with, had two, F5 and F9.
