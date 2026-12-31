<picture>
  <source media="(prefers-color-scheme: dark)" srcset="design/dark.png">
  <source media="(prefers-color-scheme: light)" srcset="design/light.png">
  <img alt="Humboldt" src="design/light.png" width="720">
</picture>

# A small language for programs that machines write

An AI model writes a Humboldt program from [one page](src/page.txt). Humboldt checks it, turns it into [Emperor](https://github.com/KirtusJ/Emperor) machine code, checks that too, and runs it. The program can use only its inputs and its own memory, unless you allow more.

```sh
chmod +x humboldt
echo 'fn main(text) { put(decimal(count(text, 10)), " lines\n") }' > lines.txt
./humboldt run lines.txt README.md
```

The command is one file: [`humboldt`](humboldt) for Linux and [`humboldt.exe`](humboldt.exe) for Windows, both for x86-64 and about 500 KB. It needs nothing else: no Rust, C, Python or C library. It is itself written in Humboldt, apart from a gate of 4.8 KB, or 6.0 KB on Windows, and it builds itself.

This is an alpha, version 0.6.1. It is tested on Linux and Windows after every change. Reviews found serious mistakes in versions [0.2](acr/04_Reviews.md) and [0.3](acr/05_Review_of_0.3.md). They are repaired and written down there. Do not rely on it where a mistake would hurt. The current version is on `main`. The other branches are earlier work that `main` contains or has replaced.

[One page](src/page.txt) · [Evidence](acr/03_Steelman.md) · [Reviews](acr/04_Reviews.md) · [Format](docs/HB03.md) · [Machine code](docs/EH02.md) · [Tests](tests/README.md) · [Artwork](design/README.md) · [License](LICENSE)

## Use

| | |
|---|---|
| `humboldt run FILE [INPUT...]` | run a program, or the text of one |
| `humboldt make TEXT` | turn text into a program (`.hb`) and its notes (`.hn`). `--output FILE` names it |
| `humboldt show PROGRAM` | show the text, or with `--plain` the instructions |
| `humboldt serve PROGRAM` | run it once for each line of standard input, and write what it gives after each |
| `humboldt mcp [PROGRAM...]` | offer Humboldt and your programs as tools to an AI model |
| `humboldt code PROGRAM` | give the Emperor machine code |
| `humboldt table` | print the page |

To give it to Claude Code: `claude mcp add --transport stdio humboldt -- /path/to/humboldt mcp`. Any other client that starts a tool server by a command works the same way.

A program gets files, the clock, random numbers or other commands only by an option, such as `--read FOLDER` or `--allow time`. `humboldt help` lists them.

A script can ask for the exit status. 0: the program finished. 1: it has a mistake, was refused or stopped. 2: the mistake is outside of it, such as a missing file, library or folder, or a wrong option. A program that writes with `put` gives its own status when it finishes. `serve` goes on after a line that stopped, and ends with 0.

A program is bytes. Its text and comments are in a file of their own beside it, and their first line holds the SHA-256 of the program they belong to.

## How it works

```mermaid
flowchart LR
  T["text"] -->|compiler| P["program, HB03"]
  P -->|translator| C["machine code, EH02"]
  C --> R{"receiver"}
  R -->|accepted| G["runs in its own cell"]
  P -->|on a chip| M["portable machine"]
```

The compiler, the translator and the receiver are Humboldt programs. Nobody has to trust the first two. The receiver looks at the finished machine code and accepts only code that stays in its memory and ends after a number of steps. It has 1,429 bytes, because each of its rules concerns one instruction or one jump.

## What is here

| | |
|---|---|
| [`humboldt`](humboldt), [`humboldt.exe`](humboldt.exe) | the command |
| [`src`](src) | the programs it is made of, and the gate |
| [`programs`](programs) | examples |
| [`core`](core), [`device`](device) | the portable machine in Rust and its C interface, for chips |
| [`receiver`](receiver) | the receiver a second time, in Rust, for hosts and tests |
| [`docs`](docs), [`acr`](acr), [`tests`](tests) | the two formats, the review, the tests |

| Program | Bytes | |
|---|---:|---|
| [`er01`](programs/er01.hn) | 1,663 | checks Emperor's ER01 machine code against its policy |
| [`sums`](programs/sums.hn) | 1,229 | checks files against a list of SHA-256 sums |
| [`sha256`](programs/sha256.hn) | 894 | SHA-256 |
| [`lines`](programs/lines.hn) | 361 | counts the lines of all files git knows in a folder |
| [`limit`](programs/limit.hn) | 334 | writes Emperor's machine code for "at most N" |
| [`sort`](programs/sort.hn) | 280 | sorts lines |
| [`rows`](programs/rows.hn) | 206 | counts CSV rows as Python's `csv` does |
| [`crc32`](programs/crc32.hn) | 145 | CRC-32 |
| [`thermostat`](programs/thermostat.hn) | 121 | a heater's rule, with state kept between runs |
| [`words`](programs/words.hn) | 45 | counts words |

## Humboldt OS

[![Three windows on a map of Chimborazo: a text editor, a terminal, and a guide](https://raw.githubusercontent.com/KirtusJ/Humboldt-OS/main/desk.jpg)](https://github.com/KirtusJ/Humboldt-OS)

[Humboldt OS](https://github.com/KirtusJ/Humboldt-OS) is a small operating system with a desk, a network and a web reader. Everything above a gate of 11 KB is written in Humboldt, the kernel too, and no program enters the processor before the receiver has judged it. It is a first alpha and ran in emulated computers only.

## Build it yourself

With the command:

```sh
./humboldt run src/build.hb --read src --allow programs | cmp - humboldt
./humboldt run src/build.hb = =windows --read src --allow programs | cmp - humboldt.exe
```

Without it, by another machine and a second compiler:

```sh
cargo build --release
python3 tests/bootstrap.py "target/release/hh run"
```

To change a part, edit its `.hn` file, run `humboldt make` on it, and build.

The gate is lines of assembler, [`gate.s`](src/gate.s). [`as.hb`](src/as.hn), a Humboldt program too, makes its bytes, and the build checks them. After a change to those lines:

```sh
./humboldt run src/build.hb = =build.hn --read src --allow programs > new && mv new src/build.hn
./humboldt make src/build.hn
```

For [`routines.s`](src/routines.s) it is `x64.hn` instead. `as.hb` takes other files as well: `humboldt run src/as.hb =FILE.s --read FOLDER --output CODE`.

A text can begin with `use name`. Then it can use what `name.txt` beside it holds, except names that begin with `_`, and the program contains only what it uses of that. Any other name can be defined only once in all these files.

## On a chip

[`device`](device) is a static library with one C function. The checker and the machine of version 0.4 took 8,326 bytes of program memory on a Cortex-M4, 9,732 on a Cortex-M0+ and 10,682 on RISC-V, and 1.8 to 2.4 KB of stack. `stop` and the four functions on 64 bits came later and were not measured there. On x86-64 they add 4%. [`heater.c`](device/heater.c) shows the idea: the firmware stays in C, and the rule that decides when to heat is a program that can be replaced while the heater runs.

## Limits

- Machine code exists for Linux and Windows on x86-64 only. Elsewhere the portable machine runs programs, which took 11 to 23 times as long here.
- A check says that a program is safe to run, not that it is right.
- `--allow commands` gives a program everything you can do.
- `--allow functions` lets it call [machine code that Canary has checked](docs/HB03.md#functions-built-into-the-command), if the command was made with some. The steps do not limit how long that runs.
- Folders for `--read` and `--write` need Linux 5.6 or later, or Windows 10 or later.
- On Linux the kernel is a second wall behind the gate. It lets the process open only files in the folders you gave, if it has Landlock (5.13 or later). Windows has no such wall here.
- `humboldt.exe` is not signed, so Windows may warn before it starts.
- A folder given to `serve` or `mcp` is the one that exists at the first run. If it is replaced by another of the same name, start again.
- There are no fractions and no maps. Values other than integers, bytes and lists do not exist.
- An integer has 64 bits. Longer ones can be made of `add64`, `mul64`, `high64` and `below64`, one step at a time.
- A library is text beside the program. There is no collection of libraries yet.
- A function cannot have the name of a built-in one, and two files cannot define the same name. In version 0.4 one of them won without a word. Such texts need another name now. Programs that were made from them still run.
- `join` and `signed` came in version 0.5.1, when texts already had functions with these names. So a text or a library can define them, and then they mean that in all files of the program, also in a library that expected the built-in one.
- Up to version 0.5, a mistake in the text of a program had the exit status 2. Now it has 1. A missing folder had 1 and has 2 now.
- Up to version 0.5, a text without `fn main` ran its first function, and nobody was told about an input too many. Both are refused now. How many inputs there can be is only known from the text, or from the notes beside a program. Without them a program takes up to four and ignores what it does not use.
- "Input 2 is missing" is added when a program stopped at a wrong kind of value or a power said no, and `main` takes more inputs than there were. It does not say that this was the cause.
- If a program stops inside `decimal`, `number`, `join` or `signed`, the message shows the lines that call this function, at most four. Which of them it was is not known.
- A program can have 256 KiB, 4,096 functions and 255 pieces of data and different texts in quotes.
- `--executable` marks a file that is there already before the program starts, because behind the wall nobody can. It stays marked if the program stops then, and its content stays as it was.
- With `put`, a program's answer is its exit status: 0 to 255, and any other answer becomes 255. In version 0.3 an answer of 256 looked like a success. Give 0 for success, and write counts to the output.
- A name that may have no value where it is read is refused since 24 December 2026. A program made before that keeps its bytes. Its text may need one line more to be made again, which gives the name a value before the `if` or the loop.

It is named after the Humboldt penguin and after Alexander and Wilhelm von Humboldt, and belongs to [the Emperor family](https://github.com/KirtusJ/Emperor-Family). Kirtus Justus created and named it. [AI acknowledgements](ACKNOWLEDGEMENTS.md)
