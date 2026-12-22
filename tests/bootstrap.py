#!/usr/bin/env python3
"""Builds the humboldt command without the humboldt command, and compares the bytes.

usage: tests/bootstrap.py HUMBOLDT EXECUTOR...
where EXECUTOR runs one program on inputs, for example "target/release/hh run" or "python3 tests/second.py run"

Every step of the build is a Humboldt program: the compiler, the translator, and the one that writes the file.
Any machine that runs Humboldt can do them. If a machine written separately gives the same bytes, then the command
is what its texts say, unless both machines are wrong in the same way."""
import os, re, struct, subprocess, sys, tempfile
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/src/'
want = open(sys.argv[1], 'rb').read(); load = lambda n: open(S + n, 'rb').read()
for e in sys.argv[2:]:
    with tempfile.TemporaryDirectory() as d:
        def run(program, *inputs):
            names = []
            for i, b in enumerate((program, *inputs)): names.append(f'{d}/{i}'); open(names[-1], 'wb').write(b)
            r = subprocess.run([*e.split(), *names], capture_output=True)
            if r.returncode: sys.exit(f'{e}: {r.stderr.decode()[:300]}')
            return r.stdout
        def make(name):
            r = run(load('make.hb'), load(name + '.hn')); m = re.search(rb'(-?\d+)\n$', r); n = int(m[1])
            if n <= 0 or r[:n] != load(name + '.hb'): sys.exit(f'{e}: {name}.hb does not come from its text')
            return r[:n]
        # The compiler could carry a mistake or a trick from one version of itself to the next. A second compiler,
        # which shares no code with it, makes the same text. What that gives makes the text again.
        subprocess.run([sys.executable, os.path.dirname(os.path.abspath(__file__)) + '/first.py', S + 'make.hn', d + '/first'], check=True, capture_output=True)
        r = run(open(d + '/first', 'rb').read(), load('make.hn'))
        if r[:len(load('make.hb'))] != load('make.hb'): sys.exit(f'{e}: the second compiler leads to another make.hb')
        parts = []
        for name, setup in (('eh01', b'\0\1\0'), ('humboldt', b'\xff\x82\0'), ('x64', b'\0\2\0'), ('make', b'\0\1\0')):
            b = make(name); parts += [run(load('x64.hb'), b, setup), b]
        parts += [load('page.txt'), load('help.txt')]
        got = run(make('build'), struct.pack('<I', len(parts)) + b''.join(struct.pack('<I', len(b)) + b for b in parts))
        if got != want: sys.exit(f'{e}: {len(got)} bytes, and they differ')
        print(f'{e}: the same {len(got)} bytes')
