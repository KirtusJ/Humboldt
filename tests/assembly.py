#!/usr/bin/env python3
"""Do GNU as and ld make the bytes in build.hn and x64.hn of gate.s, linux.s, windows.s and routines.s, too?

usage: tests/assembly.py     needs as, ld and objcopy (GNU binutils)
The bytes come from src/as.hb, and build.hb checks and renews them. This is a second opinion by programs that share nothing with it."""
import os, re, subprocess, sys, tempfile
if not __debug__: sys.exit('Run Python without -O.')
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/src/'
with tempfile.TemporaryDirectory() as d:
    def assembled(name, script, section, options):
        subprocess.run(['as', '--64', '-mindex-reg', '-I', S, *options, S + name, '-o', d + '/o'], check=True)
        if script: subprocess.run(['ld', '--no-warn-rwx-segments', '-z', 'noexecstack', '-e', '0', '-T', S + script, d + '/o', '-o', d + '/elf'], check=True)
        subprocess.run(['objcopy', '-O', 'binary', '-j', section, d + ('/elf' if script else '/o'), d + '/b'], check=True)
        return open(d + '/b', 'rb').read()
    for name, script, section, options, notes, item in (('gate.s', 'linux.ld', '.text', [], 'build.hn', 'LINUX'), ('gate.s', 'windows.ld', '.text', ['--defsym', 'WINDOWS=1'], 'build.hn', 'WINDOWS'),
            ('gate.s', 'windows.ld', '.imports', ['--defsym', 'WINDOWS=1'], 'build.hn', 'IMPORTS'), ('routines.s', None, '.text', [], 'x64.hn', 'HELP')):
        want = assembled(name, script, section, options); t = open(S + notes).read(); m = re.search(rf'data {item} = ((?:[0-9a-f]{{2}}\s+)+)', t); got = bytes.fromhex(m[1])
        if got != want: sys.exit(f'GNU as makes {len(want)} bytes of {name}, and {notes} holds {len(got)} others')
        print(f'GNU as makes the {len(got)} bytes of {item} in {notes} of {name}, too')
