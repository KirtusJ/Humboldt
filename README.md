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

The command is one file of 389 KB for Linux on x86-64. It needs nothing else: no Rust, C, Python or libc. It is itself written in Humboldt, apart from a gate of 3,120 bytes, and it builds itself.

This is an alpha, version 0.2. Nobody outside the project has reviewed it. Do not rely on it where a mistake would hurt.

[One page](src/page.txt) · [Evidence](acr/03_Steelman.md) · [Format](docs/HB02.md) · [Machine code](docs/EH01.md) · [Tests](tests/README.md) · [Artwork](design/README.md) · [License](LICENSE)

## Use

| | |
|---|---|
| `humboldt run FILE [INPUT...]` | run a program, or the text of one |
| `humboldt make TEXT` | turn text into a program (`.hb`) and its notes (`.hn`) |
| `humboldt show PROGRAM` | show the text, or with `--plain` the instructions |
| `humboldt serve PROGRAM` | run it once for each line of standard input |
| `humboldt mcp [PROGRAM...]` | offer Humboldt and your programs as tools to an AI model |
| `humboldt code PROGRAM` | give the Emperor machine code |
| `humboldt table` | print the page |

A program gets files, the clock, random numbers or other commands only by an option, such as `--read FOLDER` or `--allow time`. `humboldt help` lists them.

A program is bytes. Its text and comments are in a file of their own beside it, and their first line holds the SHA-256 of the program they belong to.

## How it works

```mermaid
flowchart LR
  T["text"] -->|compiler| P["program, HB02"]
  P -->|translator| C["machine code, EH01"]
  C --> R{"receiver"}
  R -->|accepted| G["runs in its own cell"]
  P -->|on a chip| M["portable machine"]
```

The compiler, the translator and the receiver are Humboldt programs. Nobody has to trust the first two. The receiver looks at the finished machine code and accepts only code that stays in its memory and ends after a number of steps. It has 1,770 bytes, because each of its rules concerns one instruction or one jump.

## What is here

| | |
|---|---|
| [`humboldt`](humboldt) | the command |
| [`src`](src) | the programs it is made of, and the gate |
| [`programs`](programs) | examples |
| [`core`](core), [`device`](device) | the portable machine in Rust and its C interface, for chips |
| [`receiver`](receiver) | the receiver a second time, in Rust, for hosts and tests |
| [`docs`](docs), [`acr`](acr), [`tests`](tests) | the two formats, the review, the tests |

| Program | Bytes | |
|---|---:|---|
| [`er01`](programs/er01.hn) | 1,519 | checks Emperor's ER01 machine code against its policy |
| [`sha256`](programs/sha256.hn) | 923 | SHA-256 |
| [`limit`](programs/limit.hn) | 378 | writes Emperor's machine code for "at most N" |
| [`lines`](programs/lines.hn) | 375 | counts the lines of all files git knows in a folder |
| [`sort`](programs/sort.hn) | 313 | sorts lines |
| [`thermostat`](programs/thermostat.hn) | 149 | a heater's rule, with state kept between runs |
| [`crc32`](programs/crc32.hn) | 97 | CRC-32 |
| [`rows`](programs/rows.hn) | 87 | counts CSV rows, also with quoted line breaks |
| [`words`](programs/words.hn) | 46 | counts words |

## Build it yourself

With the command:

```sh
./humboldt run src/build.hb --read src --allow programs | cmp - humboldt
```

Without it, by another machine and a second compiler:

```sh
cargo build --release
python3 tests/bootstrap.py humboldt "target/release/hh run"
```

To change a part, edit its `.hn` file, run `humboldt make` on it, and build.

## On a chip

[`device`](device) is a static library with one C function. The checker and the machine take 7,912 bytes of program memory on a Cortex-M4, 9,148 on a Cortex-M0+ and 9,866 on RISC-V, and about 1.8 KB of stack. [`heater.c`](device/heater.c) shows the idea: the firmware stays in C, and the rule that decides when to heat is a program that can be replaced while the heater runs.

## Limits

- Machine code exists for Linux on x86-64 only. Elsewhere the portable machine runs programs 10 to 40 times slower.
- A check says that a program is safe to run, not that it is right.
- `--allow commands` gives a program everything you can do.
- Folders for `--read` and `--write` need Linux 5.6 or later.
- There are no fractions, no maps and no libraries. Values other than integers, bytes and lists do not exist.

It is named after the Humboldt penguin and after Alexander and Wilhelm von Humboldt. Kirtus Justus created and named it. [AI acknowledgements](ACKNOWLEDGEMENTS.md)
