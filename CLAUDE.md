# For the Claude that works on Humboldt

The session under the moniker **Claude 1** has the whole family in its care. What was asked for, the rules that Kirtus Justus set, how to work and where everything stands is written in one place, so that it cannot say different things:

- [CLAUDE.md of Tailorbird OS](https://github.com/KirtusJ/Tailorbird-OS/blob/main/CLAUDE.md): the standing instructions
- [NOTES.md there](https://github.com/KirtusJ/Tailorbird-OS/blob/main/NOTES.md): the state of all repositories, next steps, known mistakes

**Claude 2** is another session and works in branches `claude-2/…`. Look at its pull requests before you change the same files.

## Only here

- `src/humboldt.hn` is the compiler and the command, `src/x64.hn` the translator to machine code, `src/eh02.hn` the receiver, `src/gate.s` the gate, `src/as.hn` the assembler. After a change to `humboldt.hn` run `./humboldt make src/humboldt.hn`. How the command builds itself stands in the README. The build has to give the same bytes as the committed `humboldt` and `humboldt.exe`.
- `page.txt` is the whole language on one page. It is what a model gets, so it has to stay short and right.
- The version stands in several places: `humboldt.hn` (`RELEASE`), `help.txt`, README, the Cargo files and `tests/command.py`.
- A slice is a view and not a copy. That has cost us two mistakes.
