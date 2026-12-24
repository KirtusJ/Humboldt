#!/usr/bin/env python3
"""Builds the humboldt command without the humboldt command, for Linux and for Windows, and compares the bytes.

usage: tests/bootstrap.py EXECUTOR...
where EXECUTOR runs one program on inputs, for example "target/release/hh run" or "python3 tests/second.py run"

Every step of the build is a Humboldt program: the compiler, the translator, the assembler, and the one that writes the file.
Any machine that runs Humboldt can do them. If a machine written separately gives the same bytes, then the command
is what its texts say, unless both machines are wrong in the same way."""
import os, re, struct, subprocess, sys, tempfile
if not __debug__ or len(sys.argv) < 2: sys.exit(__doc__)
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/src/'
load = lambda n: open(S + n, 'rb').read()
for e in sys.argv[1:]:
    with tempfile.TemporaryDirectory() as d:
        def run(program, *inputs):
            names = []
            for i, b in enumerate((program, *inputs)):
                names.append(f'{d}/{i}')
                with open(names[-1], 'wb') as f: f.write(b)
            r = subprocess.run([*e.split(), *names], capture_output=True)
            if r.returncode: sys.exit(f'{e}: {r.stderr.decode()[:300]}')
            return r.stdout
        def make(name):
            r = run(load('make.hb'), load(name + '.hn')); m = re.search(rb'(-?\d+)\r?\n$', r); n = int(m[1])
            if n <= 0 or r[:n] != load(name + '.hb'): sys.exit(f'{e}: {name}.hb does not come from its text')
            return r[:n]
        # The compiler could carry a mistake or a trick from one version of itself to the next. A second compiler,
        # which shares no code with it, makes the same text. What that gives makes the text again.
        subprocess.run([sys.executable, os.path.dirname(os.path.abspath(__file__)) + '/first.py', S + 'make.hn', d + '/first'], check=True, capture_output=True)
        r = run(open(d + '/first', 'rb').read(), load('make.hn'))
        if r[:len(load('make.hb'))] != load('make.hb'): sys.exit(f'{e}: the second compiler leads to another make.hb')
        parts = []
        for name, setup in (('eh02', b'\0\1\0'), ('humboldt', b'\xff\x82\0'), ('x64', b'\0\2\0'), ('make', b'\0\x82\0')):
            b = make(name); parts += [run(load('x64.hb'), b, setup), b]
        parts += [load('page.txt'), load('help.txt'), b'']
        # The gate and the fixed routines, from their lines of assembler. This is what build.hb does on the way when it can.
        files = b''.join(n.encode() + b'\0' + struct.pack('<I', len(load(n))) + load(n) for n in ('gate.s', 'linux.s', 'windows.s', 'linux.ld', 'windows.ld', 'routines.s')); a = make('as')
        for item, notes, *inputs in (('LINUX', 'build.hn', b'gate.s', b'linux.ld', b'', b'.text'), ('WINDOWS', 'build.hn', b'gate.s', b'windows.ld', b'WINDOWS', b'.text'), ('IMPORTS', 'build.hn', b'gate.s', b'windows.ld', b'WINDOWS', b'.imports'), ('HELP', 'x64.hn', b'routines.s')):
            got = re.sub(rb'0\r?\n\Z', b'', run(a, inputs[0] + b'\0' + files, *inputs[1:]))     # its answer comes last
            want = bytes.fromhex(re.search(rf'data {item} = ((?:[0-9a-f]{{2}}\s+)+)', load(notes).decode())[1])
            if got != want: sys.exit(f'{e}: as.hb gives {len(got)} bytes for {item}, and {notes} holds {len(want)} others: {got[:200]}')
        print(f'{e}: the same bytes for the gates and the routines')
        archive = struct.pack('<I', len(parts)) + b''.join(struct.pack('<I', len(b)) + b for b in parts); build = make('build')
        for system, name in ((b'linux', 'humboldt'), (b'windows', 'humboldt.exe')):
            got, want = run(build, archive, system), open(S + '../' + name, 'rb').read()
            if got != want: sys.exit(f'{e}: {name} has {len(want)} bytes. This gives {len(got)}, and they differ')
            print(f'{e}: the same {len(got)} bytes for {name}')
