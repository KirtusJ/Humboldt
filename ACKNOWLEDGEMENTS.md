# AI acknowledgements

Kirtus Justus created and named Humboldt. He set its purpose: a machine-first bytecode language under the Emperor protocol, with comments in a file of their own, tied by checksum, that removes the need for other languages between assembler and desktop. He directed its review.

- **Claude**, by Anthropic, grounded the idea in outside sources, designed the two formats, checked and repaired what the reviews found, wrote the programs, the gate, the portable machine, the tests and the documents, and drew the penguin.
- **Claude Haiku and Claude Sonnet** wrote the programs of the trial from the page alone, and reported what the page lacked.
- **An audit** of Emperor, Humboldt and three operating systems, run in the Antigravity CLI, found ten problems in version 0.2, most of them in the gate. Its report does not name the model.
- **A second review**, an Adversarial Claim Review beside CPython, showed that three tests could pass without testing, and that the speed claim went too far. Its named reviewers are **Tern**, who took part through Antigravity, and **Fennel**, who used Claude Opus 5.6. The table in [`crc32`](programs/crc32.hn) follows its idea.
- **A third audit**, also in the Antigravity CLI and without a name, found more than forty places in version 0.3. The most important was a rule about memory that three implementations had wrong together.
- **A fourth review**, again with **Tern** and **Fennel**, found a mistake in the constants of version 0.4 before it was published.

**[Humboldt OS](https://github.com/KirtusJ/Humboldt-OS)** was asked for by Kirtus Justus and designed and written by **Claude**, by Anthropic: the gate, the kernel, the drivers, the programs, the tests and the documents. What comes from others is named in its [notices](https://github.com/KirtusJ/Humboldt-OS/blob/main/NOTICES.md).

Humboldt builds on [Emperor](https://github.com/KirtusJ/Emperor), whose receiver decides from the exact bytes, and checks its ER01 program against Emperor and [Splendida](https://github.com/KirtusJ/Splendida).
