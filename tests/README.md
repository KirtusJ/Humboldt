# Tests

`cargo build --release` first. It builds `target/release/hh`, which runs programs in the portable machine and as machine code. The Python tests need Python 3 and only the packages named here.

| Test | What it compares | Last run |
|---|---|---|
| `cargo test --release` | Rules of the portable machine. Random programs, with every reference checked before every instruction | 8 passed, 200,000 programs. `ROUNDS=4000000` for more |
| `hh fuzz src/x64.hb 3000000 101` | The portable machine and translated machine code: output, state, steps, reason and offset | 3,000,000 programs, no difference |
| `hh receivers src/x64.hb src/eh01.hb 5000000 102` | The two receivers on altered machine code. What they accept is run | 5,000,000 images, no difference. 1,568,754 accepted and run |
| `hh texts src/x64.hb src/make.hb 700000 11 programs/*.hn src/*.hn` | The compiler on damaged texts. It must name a line or give a program the checker accepts | 2,100,000 texts, no failure |
| `tests/text.py humboldt 1500 1` | Random texts and the same in Python | 1,555 over two seeds, no difference |
| `tests/second.py compare target/release/hh 30000 1` | A second implementation in Python | 30,000 programs, no difference |
| `tests/bootstrap.py humboldt "target/release/hh run"` | Builds the command with other machines and a second compiler | the same bytes, also with `"python3 tests/second.py run"` |
| `tests/gate.py humboldt` | Machine code that attacks the gate | 20 attacks ended in their own cell |
| `tests/command.py humboldt` | Options, powers, folders, state, serving, notes, exit status, and the programs against Python | 1,486 uses as expected |
| `tests/mcp_client.py humboldt` | The official MCP client (`pip install mcp`) | 16 calls as expected |
| `tests/assembly.py` | `gate.s` and `routines.s` with the bytes in the programs (GNU binutils) | the same bytes |
| `tests/emperor/run.sh EMPEROR SPLENDIDA HUDDLE` | `er01.hb` with Emperor's and Splendida's own checkers | 371,262 cases, no difference |
| `tests/chip/build.sh`, `tests/chip/emulate.py` | Size on three chips, no panic code, and the desktop's answers in an emulator (`pip install unicorn`) | all answers equal |
| `device/test.c` | The heater with every one-byte change of its rule, under the address and undefined-behaviour checks of GCC | 37,995 changed rules, no error |
| `acr/trial/score.py` | The programs AI models wrote, on hidden inputs | 16 of 16 right at the first attempt |
| `tests/speed/run.py humboldt` | Five tasks in five languages | see [the Steelman](../acr/03_Steelman.md) |

Every combination of prefix, operation and operands, judged by both receivers and then by Capstone (`pip install capstone`):

```sh
python3 - <<'P' > forms.txt
t = open('src/eh01.hn').read(); i = t.index('fn main('); j = t.index('fn classes()')
print(t[:i] + 'fn main(c) { t = classes() o = bytes(len(c) / 16) for i in 0 .. len(o) { o[i] = length(c, i * 16, t) } put(o) return 0 }\n' + t[j:])
P
./humboldt make forms.txt
target/release/hh forms src/x64.hb forms.hb accepted
python3 tests/decode.py accepted
```

To run the heater test:

```sh
cc -std=c11 -fsanitize=address,undefined -Idevice device/test.c target/release/libhumboldt_device.a -lpthread -ldl -lm -o heater-test
./heater-test programs/thermostat.hb
```

All implementations and the tests come from the same author. A misunderstanding they share would not show up here. The chips were emulated, not real.
