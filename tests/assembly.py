#!/usr/bin/env python3
"""Do gate.s and routines.s describe the bytes in build.hb and x64.hb?

usage: tests/assembly.py [--write]     needs as, ld and objcopy (GNU binutils)
With --write the bytes in build.hn and x64.hn are replaced by what the descriptions give. Then make them again."""
import os, re, subprocess, sys, tempfile
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/src/'
with tempfile.TemporaryDirectory() as d:
    def assembled(name, script):
        subprocess.run(['as', '--64', '-mindex-reg', S + name, '-o', d + '/o'], check=True)
        if script: subprocess.run(['ld', '--no-warn-rwx-segments', '-z', 'noexecstack', '-T', S + script, d + '/o', '-o', d + '/elf'], check=True)
        subprocess.run(['objcopy', '-O', 'binary', '-j', '.text', d + ('/elf' if script else '/o'), d + '/b'], check=True)
        return open(d + '/b', 'rb').read()
    for name, script, notes, item in (('gate.s', 'gate.ld', 'build.hn', 'GATE'), ('routines.s', None, 'x64.hn', 'HELP')):
        want = assembled(name, script); t = open(S + notes).read(); m = re.search(rf'data {item} = ((?:[0-9a-f]{{2}}\s+)+)', t); got = bytes.fromhex(m[1])
        if '--write' in sys.argv: t = t[:m.start(1)] + '\n'.join(want[i:i + 32].hex(' ') for i in range(0, len(want), 32)) + '\n\n' + t[m.end(1):]; open(S + notes, 'w').write(t); got = want
        if got != want: sys.exit(f'{name} describes {len(want)} bytes, and {notes} holds {len(got)} others')
        print(f'{name} describes the {len(got)} bytes of {item} in {notes}')
