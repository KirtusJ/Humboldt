# Review of version 0.3

A third review looked at version 0.3, commit `2809ddd`, on Windows. It has more than forty findings. Its report does not name its author. It was made in the Antigravity CLI, like the first audit. Each finding was tried here or read in the code. This page lists what held and what version 0.4 does about it. It belongs to the construction of the Steelman.

## What broke a claim

| | Finding | Tried here | Change |
|---|---|---|---|
| H1 | An object that a function stores in an older list on behalf of the function between them breaks the order in which memory is released. A program could then write over the kinds in a list. It stayed in its cell | Yes: a list element of kind 42 | The order is kept, in all three machines. New random programs that nest such calls find the old mistake after about 9,000 |
| EH-F1 | The two receivers count a jump to a count differently, by up to 16 bytes at the limit of 32,000 | Yes | The Rust receiver counts like the other. 210 images around the limit are a test |
| H2 | The translator runs out of its own memory on some valid programs | Read | It takes more |
| H3 | A variable could take the register that stands for nil | Yes | The register stays free |
| GATE-1, GATE-2 | A program could read the answer of an earlier program's child, and run its code again | Yes | Both are cleared with the cell |
| WIN-W3 | Vector registers kept their content from one program to the next, on both systems | Yes, all 16 | Cleared before each program |
| WIN-W1 | On Windows a program could get more memory than its limit, by lying about it | Yes, the same lie is a test | The gate looks at its own number |
| CLI-1 to CLI-4 | A very long line ended the tool server, a slow long line took memory for each piece, long answers of `show` were not cut, and after the tool `run` other tools could no longer start commands | First and last yes, the others read | Lines have a limit, pieces are released, all answers are cut, and the wall depends on what the server was started with |

## What was weaker than it should be

| | Finding | Change |
|---|---|---|
| GATE-3, GATE-4 | The command did not notice a disk that is full. A program could give another more input than that one may use | Both repaired |
| LIN-1 to LIN-3 | The second wall on Linux did not notice if it could not be built, let memory be writable and executable, and was open for all files with `--keep` and `--output` | It stops the command then, forbids such memory, and opens only the folder of that file |
| WIN-W2 | Code that uses up its stack ended the whole command on Windows | A page before the end reports it. Tested on Windows |
| WIN-W4, WIN-W6 | Started commands inherited the server's own input and output. One that never stops writing was waited for forever | Not inherited any more. It is ended |
| WIN-W5 | A program could create files named like devices, which Windows cannot delete | Refused, and so are names that end in a dot or a space |
| WIN-W7 | `humboldt.exe` asked to be moved in memory but had no list for it | It has one |
| H5 | The C interface trusted lengths and kinds | It checks them |
| H6 to H8 | The compiler took `for i in 0 .. i` wrongly, overlooked words before `{` and digits followed by letters, and cut long texts | Each is a mistake with a line now, or right |
| CLI-5 to CLI-7 | Two tools could share a name, and input that is not hexadecimal became empty | Both refused |
| LIN-4 | New files were readable by their owner only | They follow the user's settings |

## What stays

- A message without `"jsonrpc":"2.0"` is still answered. The server reads generously here.
- Calls that a signal interrupts are not repeated on Linux. The process has no handlers for such signals.
- `write` still answers 0 when a file could not be written whole. That is documented. The command now looks.

The most valuable part of this review is H1. Three machines written separately agreed on a wrong rule, because one author gave them the same one. No comparison between them could find that.

## Four more, from use

Kirtus Justus passed on four observations while version 0.4 was being made. All four were true for version 0.3.

| Observation | Change |
|---|---|
| A file of 300 MB ends the command with "humboldt has a mistake" | The largest input is 268,435,424 bytes. More is a message with status 2. Input from a pipe takes less memory on the way |
| The largest whole numbers are refused in decimal and accepted in hexadecimal | Both go up to 9,223,372,036,854,775,807. Constants are calculated with all 64 bits |
| A program that uses `put` and returns 256 looks like a success | An exit status is 0 to 255. Every other answer becomes 255 |
| Comparing nil with `==` stops the program, which the page barely mentions | The page says it where it introduces nil |

## A look at version 0.4 before it was finished

A fourth review looked at commit `ae1dff2` on Windows and Linux. Its reviewers include Tern and Fennel, who also took part in the second one. It built both commands and got the same bytes, and repeated the tests. Three more observations came through Kirtus Justus.

| Finding | Change |
|---|---|
| `-4611686018427387904 * 2` as a constant is refused as too large, though the result, -9223372036854775808, is a number | Right, and so was every product of this value: 124 of 124 were refused. The compiler compared with the limit above 0. Repaired |
| A program that names a missing library and uses nothing of it runs, with status 0 | A missing library is a mistake with status 2 |
| A library cannot use another library, and the page does not say so | It can now, also in a circle. A mistake is reported with the name of the library and the line in it |
| The tool server takes text and hexadecimal at once and ignores one of them. An input that is missing is empty | Two are refused. A missing one is nil, as with the command |
| The new exit status needs a note for whoever relied on the old one | It is in the README |
| The README still says version 0.3, no libraries, and below 400 KB | Brought up to date |

## Found in use after version 0.4

| Finding | Change |
|---|---|
| `humboldt serve d.hb` gives zeros and a stray byte for the line after one that divided by zero. With `d.txt` it is right. The [notes of the Emperor family](https://github.com/KirtusJ/Emperor-Family/blob/main/notes/humboldt.md) have it from Linux, and Kirtus Justus passed it on, also seen on Windows | True on both. To name the line of a stop, the command compiles the text beside the program, in the cell where the program's code was waiting. The next line of input then went to the compiler. No limit was crossed, because the compiler ran in the same cell with the same powers, but the answer was wrong and the status was 0. After a stop the program's code is now put back. A test serves both forms with several stops, and a deliberate fault shows that the test notices |
| Found while writing Canary's tools in Humboldt: `for i in 0 .. 3 { d = z[i] if d == "b" { f = d k = i } }`, and behind it `k` is no number | The serious one. A variable that begins inside a loop had its register for itself only from there on. Further up in the loop the same register held passing values, so the next turn overwrote the variable. The program then went on with a wrong value, or stopped. Memory was never at risk, because the receiver does not trust the compiler. Now a name can only be used where every way that leads there has given it a value, and the compiler says so with the line. That excludes the overwriting, costs no register and no byte, and also ends reading a name that got no value in one branch. The compiler found two such places in Humboldt's own sources, both harmless. The random comparison with Python had left out exactly these programs. It makes them now, and against the old compiler it fails at once |
