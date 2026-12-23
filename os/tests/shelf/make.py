#!/usr/bin/env python3
"""The file system with the parts that touch the disk replaced: usage: make.py ../../programs/files.txt OUT.txt"""
import re, sys
s = open(sys.argv[1]).read()
def replace(name, body):
    global s
    m = re.search(r'^fn ' + name + r'\(.*?^}\n', s, re.S | re.M)
    assert m, name
    s = s[:m.start()] + body + s[m.end():]
replace('blocks', '''fn blocks(s, how, at, from) {
    n = at >> 40
    at = at & 0xffffffffff
    if at + n > s[S_BLOCKS] { return 0 }
    if how == READ { paste(s[S_BUFFER], from, host(5, 101, at, n)) return 1 }
    return host(5, 102, at, s[S_BUFFER][from : from + n * BLOCK])
}
''')
replace('safe', 'fn safe(s) { return host(5, 103) }\n')
replace('look', '''fn look(s) {
    s[S_DISK] = 0
    s[S_BUFFER] = bytes(1 << 20)
    s[S_BLOCKS] = host(5, 104)
    if not open_shelf(s) { log("not opened") bytes(0 - s[S_BLOCKS]) }
}
''')
s = s.replace('sheet(', 'bytes(').replace('host(5, 26, STICKS)', '0 == 1')
open(sys.argv[2], 'w').write(s)
