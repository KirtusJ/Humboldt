#!/usr/bin/env python3
"""system.txt ends with the sources of the system, so that it can be read and built on itself. This brings that list up to date. With --check it only says whether it is."""
import os, sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); old = open('system.txt').read(); new = old.split('# sources\n')[0] + '# sources\n'
for d in ('lib', 'programs', 'gate'): new += ''.join(f'file {d}/{f} {d}/{f}\n' for f in sorted(os.listdir(d)) if f.endswith('.txt') or f == 'gate.s')
if '--check' in sys.argv: sys.exit(old != new and 'system.txt is not up to date: run tests/sources.py')
open('system.txt', 'w').write(new)
