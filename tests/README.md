# Tests

`cargo build --release` first. It builds `target/release/hh`, which runs programs in the portable machine and as machine code. The Python tests need Python 3 and only the packages named here. A test fails if it checked fewer things than it is known to have.

## The command

These work with `./humboldt` on Linux and `humboldt.exe` on Windows, except `wall.py`.

| Test | What it does | Last run |
|---|---|---|
| `tests/gate.py ./humboldt` | Attacks the gate with machine code that no translator would write, and with programs that misuse their powers | 83 attacks and uses on Linux, 75 on Windows |
| `tests/wall.py ./humboldt` | What the Linux kernel still allows the process if the gate had a hole. It makes the running process ask for it | 77 requests |
| `tests/command.py ./humboldt` | Options, powers, folders, state, serving, notes, exit status, and the programs against Python | 2,172 uses on Linux, 2,191 on Windows |
| `tests/messages.py ./humboldt 40000` | Damaged messages to the tool server. Python's `json` decides what each one still is | 20,026 messages on each system |
| `tests/mcp_client.py ./humboldt` | The official MCP client (`pip install mcp`) | 16 calls on each system |
| `tests/text.py ./humboldt 1200 1` | Random programs as Humboldt text and as Python | 626 texts, no difference. The rest needed too many registers |

## The formats

| Test | What it compares | Last run |
|---|---|---|
| `cargo test --release` | Rules of the portable machine. Random programs, with every reference checked before every instruction | 13 tests, 200,000 programs. `ROUNDS=4000000` for more |
| `hh fuzz src/x64.hb 3000000 101` | The portable machine and translated machine code: output, state, steps, reason and offset | 3,000,000 programs, no difference |
| `hh matrix src/x64.hb dump.hb`, after `humboldt make tests/host/dump.txt dump.hb` | The same for every instruction with 39 values for each operand | 1,287,702 cases, no difference |
| `hh edge src/x64.hb` | Both checkers on blocks of about 256 bytes and on the largest programs | 100 programs, no difference |
| `tests/second.py compare target/release/hh 60000 1` | The portable machine and a second implementation in Python | 60,000 programs, no difference |
| `hh receivers src/x64.hb src/eh02.hb 5000000 102` | The two receivers on altered machine code. What they accept is run | 5,000,000 images, no difference. 1,558,937 accepted and run |
| `hh ways src/x64.hb src/eh02.hb 20000` | How far code runs without counting, by both receivers and a third method | 20,000 images, no difference |
| `hh blocks src/x64.hb 20000` | The longest blocks that exist become code that is received | 20,000 programs, all received |
| `tests/forms.py target/release/hh` | Every combination of prefix, operation and operands, by both receivers and Capstone (`pip install capstone`) | 89,653,248 combinations, no difference |
| `hh texts src/x64.hb src/make.hb 700000 11 programs/*.hn src/*.hn` | The compiler on damaged texts. It must name a line or give a program the checker accepts | 2,100,000 texts in three runs, no failure |

## The build

| Test | What it compares | Last run |
|---|---|---|
| `tests/bootstrap.py "target/release/hh run"` | Builds both commands with other machines and a second compiler, [`first.py`](first.py), and assembles the gates | the same bytes, also with `"python3 tests/second.py run"` |
| `tests/assembly.py` | What GNU `as` and `ld` make of the four `.s` files with the bytes in the programs, which come from [`as.hb`](../src/as.hn) | the same bytes |
| `tests/assembler.py ./humboldt` | `as.hb` with GNU `as`: every form of its table, random texts with jumps, labels, numbers, macros and sections, damaged lines of the gates, and wrong lines | 440 forms in 133,274 lines, 2,000 texts and 764 damaged lines with the same bytes, 478 wrong lines refused |

## Chips, Emperor and speed

| Test | What it does | Last run |
|---|---|---|
| `tests/chip/build.sh OUT`, `tests/chip/emulate.py OUT` | Size on three chips, no panic code, and the desktop's answers in an emulator (`pip install unicorn`) | all answers equal |
| `device/test.c` | The heater with changed rules, under the address and undefined-behaviour checks of GCC | 30,855 changed rules, no error |
| `tests/emperor/run.sh 414,353 cases, no difference SPLENDIDA HUDDLE 200` | `er01.hb` with Emperor's and Splendida's own checkers | 414,353 cases, no difference |
| `acr/trial/score.py` | The programs AI models wrote, on hidden inputs | 16 of 16 right at the first attempt |
| `tests/speed/run.py ./humboldt` | Five tasks in several languages | see [the Steelman](../acr/03_Steelman.md) |

## The tests themselves

`tests/faults.py` puts one deliberate fault at a time into Humboldt and runs the tests that should notice. All 58 are noticed.

`tests/faults.py --random COUNT SEED` makes small random changes instead. Many of them change nothing, for example in a shortcut. In two rounds 271 could be made: 229 were noticed, and of the other 42, 13 showed gaps in the tests, which are closed since. The other 29 change nothing that a test can see here.

To run the heater test:

```sh
cc -std=c11 -fsanitize=address,undefined -Idevice device/test.c target/release/libhumboldt_device.a -lpthread -ldl -lm -o heater-test
./heater-test programs/thermostat.hb
```

[`check.yml`](../.github/workflows/check.yml) runs most of this on GitHub's Linux and Windows machines after every change. The last run was on Ubuntu 26.04 and Windows Server 2025.

All implementations and the tests come from the same author. A misunderstanding they share would not show up here. The chips were emulated, not real.
