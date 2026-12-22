#!/usr/bin/env python3
"""Attacks the gate of the humboldt command with machine code that the receiver accepts and no translator would write.

usage: tests/gate.py HUMBOLDT

A Humboldt program with the power to run programs hands each image to the gate. The images forge addresses,
lengths and the values both sides share. Each must end as a stop or a fault of its own cell."""
import os, struct, subprocess, sys, tempfile
H = os.path.abspath(sys.argv[1])
i32 = lambda v: struct.pack('<i', v)
class Code:
    def __init__(s): s.b = bytearray(b'\xe9' + bytes(4)); s.b[1:5] = i32(0)
    def add(s, h): s.b += bytes.fromhex(h) if isinstance(h, str) else h; return s
    def charge(s): s.add('4983ee010f82'); return s.add(i32(-64 - len(s.b) - 4))
    def li(s, r, v): return s.add(bytes([0x48 | r >> 3, 0xb8 | r & 7]) + struct.pack('<Q', v & 2**64 - 1)) if r not in (1, 3) else s.add(bytes([0x40, 0xb8 | r]) + struct.pack('<I', v))
    def store(s, r, at): return s.add(bytes([0x49 | (r >> 3) << 2, 0x89, 0x84 | (r & 7) << 3, 0x27]) + i32(at))         # [r15 + at] = r, 64 bits
    def byte(s, at, v): return s.add(bytes([0x41, 0xc6, 0x84, 0x27]) + i32(at) + bytes([v]))
    def power(s, n): s.li(2, n); s.add('e8'); return s.add(i32(-48 - len(s.b) - 4))
    def stop(s): s.add('e9'); return s.add(i32(-64 - len(s.b) - 4))
    def ret(s): return s.add('c3')
F = 0x10080 + 88                                       # where a power finds its values, and the kinds 128 later
def args(c, *v):
    for i in range(4):
        k, x = v[i] if i < len(v) else (0, 0)
        c.li(0, x).store(0, F + 8 * i).byte(F + 128 + i, k)
    return c
obj = lambda at, n: (2, n << 32 | at)
def reads(at): return bytes([0x49, 0x8b, 0x84, 0x27]) + i32(at)
tests = {
    'log from the end of the address space': args(Code(), obj(0xfffffff0, 0xffffffff)).power(2).ret(),
    'log 4 GiB': args(Code(), obj(0x1000, 0xffffffff)).power(2).ret(),
    'log protected memory': args(Code(), obj(0x5000, 64)).power(2).ret(),
    'random with a forged end of memory': args(Code().li(0, 0xfffffff0).store(0, 0).li(0, -1).store(0, 8), (1, 0x7fffffff)).power(1).ret(),
    'random with free memory behind its end': args(Code().li(0, 0x90000000).store(0, 0).li(0, 0x80000000).store(0, 8), (1, 8)).power(1).ret(),
    'random with a negative length': args(Code(), (1, -1)).power(1).ret(),
    'values from anywhere': Code().li(3, 0xffffff00).power(2).ret(),
    'a power that does not exist': args(Code(), (1, 0)).power(200).ret(),
    'a power it was not given': args(Code(), (1, 0)).power(3).ret(),
    'read input 0, which is for the command': args(Code(), (1, 0)).power(3).ret(),
    'a program of its own with more powers': args(Code().li(0, 0x40).store(0, 0x60000100).li(0, 0xff).store(0, 0x60000120), (1, 6), obj(0x60000100, 40)).power(6).ret(),
    'more output than there is': Code().li(0, 0xffffffff).store(0, 16).ret(),
    'output that starts before the output': Code().li(0, 0x1000).store(0, 16).ret(),
    'protected memory': Code().add(reads(0x7ffffff0)).ret(),
    'below its memory': Code().add('41 8b 44 27 80').ret(),
    'as far as an address reaches': Code().li(1, 0xffffffff).add('49 8b 84 0f ff ff ff 7f').ret(),
    'divide by zero': Code().add('4831d2 48f7f2').ret(),
    'nothing but stopping': Code().li(0, 0xffffffffffffffff).stop(),
}
c = Code().charge(); c.add('e8' ); c.add(i32(5 - len(c.b) - 4)); c.ret(); tests['calls without end'] = c
c = Code().charge(); c.add('e9'); c.add(i32(5 - len(c.b) - 4)); tests['a loop without end'] = c
run = '''fn main(code) {
    l = bytes(40)
    set8(l, 0, 1000000) set8(l, 8, 100) set8(l, 16, 1000) set8(l, 24, 5000000) set8(l, 32, 0x46)
    host(6, 6, l)
    host(6, 5, "HB02")
    e = host(6, 7, code)
    put("ended ", decimal(e))
    if e < 2 { a = host(6, 8) if kind(a) == 1 { put(" answer ", decimal(a)) } }
    put("\\n")
    if e == 0 { o = host(6, 10) put(decimal(len(o)), " bytes of output\\n") }
    return 0
}'''
want = {'nothing but stopping': 'ended 1', 'calls without end': 'ended 2', 'a loop without end': 'ended 1 answer 0', 'divide by zero': 'ended 2', 'protected memory': 'ended 2', 'below its memory': 'ended 2', 'as far as an address reaches': 'ended 2', 'log protected memory': 'ended 0'}
with tempfile.TemporaryDirectory() as d:
    open(d + '/run.txt', 'w').write(run)
    for name, c in tests.items():
        open(d + '/code', 'wb').write(c.b)
        r = subprocess.run([H, 'run', d + '/run.txt', d + '/code', '--allow', 'programs', '--allow', 'log', '--allow', 'random'], capture_output=True, timeout=60)
        said = (r.stdout + r.stderr).decode('latin1').strip().replace('\n', ', ')
        if r.returncode not in (0, 1) or 'ended 3' in said or len(r.stderr) > 200: sys.exit(f'{name}: status {r.returncode}: {said[:300]}')
        if name in want and not said.startswith(want[name]): sys.exit(f'{name}: {said[:300]}, expected {want[name]}')
        print(f'{name:42} {said[:150]}')
print(len(tests), 'attacks ended in their own cell')
