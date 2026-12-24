#!/usr/bin/env python3
"""Attacks the gate of the humboldt command: with machine code that the receiver accepts and no translator would write,
and with programs that use their powers against it.

usage: tests/gate.py HUMBOLDT

A Humboldt program with the power to run programs hands each image to the gate. The images forge addresses, lengths and
the values both sides share. Each must end as a stop or a fault of its own cell. The programs try to get more steps,
memory or powers than they have. The names in brackets are findings of the reviews in acr/04_Reviews.md."""
import json, os, struct, subprocess, sys, tempfile, time
from common import *
i32 = lambda v: struct.pack('<i', v)
class Code:
    def __init__(s): s.b = bytearray()
    def add(s, h): s.b += bytes.fromhex(h) if isinstance(h, str) else h; return s
    def charge(s): s.add('4983ee010f82'); return s.add(i32(-64 - len(s.b) - 4))
    def li(s, r, v): return s.add(bytes([0x48 | r >> 3, 0xb8 | r & 7]) + struct.pack('<Q', v & 2**64 - 1)) if r not in (1, 3) else s.add(bytes([0x40, 0xb8 | r]) + struct.pack('<I', v))
    def store(s, r, at): return s.add(bytes([0x49 | (r >> 3) << 2, 0x89, 0x84 | (r & 7) << 3, 0x27]) + i32(at))         # [r15 + at] = r, 64 bits
    def byte(s, at, v): return s.add(bytes([0x41, 0xc6, 0x84, 0x27]) + i32(at) + bytes([v]))
    def power(s, n): s.li(2, n); s.add('e8'); return s.add(i32(-48 - len(s.b) - 4))
    def stop(s): s.add('e9'); return s.add(i32(-64 - len(s.b) - 4))
    def back(s, op, to): s.add(op); return s.add(i32(to - len(s.b) - 4))
    def ret(s): return s.add('c3')
F = 0x10080 + 88                                       # where a power finds its values, and the kinds 128 later
def args(c, *v):
    for i in range(4):
        k, x = v[i] if i < len(v) else (0, 0)
        c.li(0, x).store(0, F + 8 * i).byte(F + 128 + i, k)
    return c
obj = lambda at, n: (2, n << 32 | at)
def reads(at): return bytes([0x49, 0x8b, 0x84, 0x27]) + i32(at)
def limits(memory, depth, output, steps, powers): c = Code(); [c.li(0, v).store(0, 0x60000100 + 8 * i) for i, v in enumerate((memory, depth, output, steps, powers))]; return c
fault = 'ended 2'
attacks = {
    'log from the end of the address space': (args(Code(), obj(0xfffffff0, 0xffffffff)).power(2).ret(), 'ended 1 answer 39'),
    'log 4 GiB': (args(Code(), obj(0x1000, 0xffffffff)).power(2).ret(), 'ended 1 answer 3'),
    'log protected memory': (args(Code(), obj(0x5000, 64)).power(2).ret(), 'ended 0'),
    'random with a forged end of memory': (args(Code().li(0, 0xfffffff0).store(0, 0).li(0, -1).store(0, 8), (1, 0x7fffffff)).power(1).ret(), 'ended 1'),
    'random with more memory than it has': (args(Code().li(0, 0xf0000000).store(0, 8), (1, 10000000)).power(1).ret(), 'ended 1 answer 37'),
    'random with free memory behind its end': (args(Code().li(0, 0x90000000).store(0, 0).li(0, 0x80000000).store(0, 8), (1, 8)).power(1).ret(), 'ended 1 answer 37'),
    'random with a negative length': (args(Code(), (1, -1)).power(1).ret(), 'ended 1 answer 37'),
    'values from anywhere': (Code().li(3, 0xffffff00).power(2).ret(), None),
    'a power that does not exist': (args(Code(), (1, 0)).power(200).ret(), 'ended 1 answer 39'),
    'a power it was not given': (args(Code(), (1, 0)).power(3).ret(), 'ended 1 answer 39'),
    'the command line': (args(Code(), (1, 1)).power(5).ret(), 'ended 1 answer 39'),
    'a program of its own with more powers': (args(limits(1, 1, 1, 1, 0xff), (1, 6), obj(0x60000100, 40)).power(6).ret(), 'ended 1 answer 39'),
    'a program in a cell it did not prepare': (args(Code(), (1, 7), (0, 0)).power(6).ret(), 'ended 1 answer 39'),
    'the lock of the command': (args(Code(), (1, 14), (1, 0)).power(6).ret(), 'ended 1 answer 39'),
    'a file of the command becomes a command': (args(Code(), (1, 15), obj(0x60000100, 1)).power(6).ret(), 'ended 1 answer 39'),
    'an order that does not exist': (args(Code(), (1, 16), (1, 0)).power(6).ret(), 'ended 1 answer 39'),
    'an order for a program that is no number': (args(Code(), obj(0x60000100, 1)).power(6).ret(), 'ended 1 answer 39'),
    'more output than there is': (Code().li(0, 0xffffffff).store(0, 16).ret(), 'refused'),
    'output that starts before the output': (Code().li(0, 0x1000).store(0, 16).ret(), 'refused'),
    'protected memory': (Code().add(reads(0x7ffffff0)).ret(), fault),
    'below its memory': (Code().add('41 8b 44 27 80').ret(), fault),
    'as far as an address reaches': (Code().li(1, 0xffffffff).add('49 8b 84 0f ff ff ff 7f').ret(), fault),
    'divide by zero': (Code().add('4831d2 48f7f2').ret(), fault),
    'nothing but stopping': (Code().li(0, 0xffffffffffffffff).stop(), 'ended 1'),
    'calls without end': (Code().charge().back('e8', 0).ret(), None if WINE else fault),
    'a loop without end': (Code().charge().back('e9', 0), 'ended 1'),
    # [F7] Code that counts nothing is short, and a power counts even where the code does not.
    'five million additions without counting': (Code().add('4801c0' * 5000000).ret(), 'ended 3'),
    '32,000 bytes without counting': (Code().add('4801c0' * 10665 + '4883c001').ret(), 'ended 0'),
    '32,001 bytes without counting': (Code().add('4801c0' * 10664 + '4883c001' * 2).ret(), 'ended 3'),
    'a jump over the count': (Code().add('4801c0' * 10000).add('e90a000000').charge().add('4801c0' * 1000).ret(), 'ended 3'),
}
main = '''fn main(code, steps) {
    l = bytes(40)
    set8(l, 0, 1000000) set8(l, 8, 100) set8(l, 16, 1000) set8(l, 24, number(steps)) set8(l, 32, 0x46)
    host(6, 6, l)
    host(6, 5, "HB03")
    e = host(6, 7, code)
    put("ended ", decimal(e))
    if e < 2 { a = host(6, 8) if kind(a) == 1 { put(" answer ", decimal(a)) } }
    put("\\n")
    if e == 0 { o = host(6, 10) put(decimal(len(o)), " bytes of output\\n") }
    return 0
}'''
# Limits for the cells of a program: as much of everything as it can ask for.
MOST = 'l = bytes(40) set8(l, 0, 0x7fffffff) set8(l, 8, 4000) set8(l, 16, 0x1ffffff0) set8(l, 24, 1 << 40)\n'
# A program that translates x and runs it in the next cell.
STARTS = MOST + '''    host(6, 6, l) host(6, 0, x) host(6, 1, "\\0\\x84\\0")
    if host(6, 7, 4) != 0 { return -99 }
    c = host(6, 10)
    host(6, 6, l) host(6, 5, x)
'''
n = 0
with tempfile.TemporaryDirectory() as d:
    def text(s, name='p.txt'): open(f'{d}/{name}', 'w', newline='', encoding='utf-8').write(s); return f'{d}/{name}'
    def go(s, *a, powers=('programs',), **k):
        global n; n += 1
        return run('run', text(s), *a, *[w for p in powers for w in ('--allow', p)], **k)
    def program(s): run('make', text(s, 'made.txt')); b = open(d + '/made.hb', 'rb').read(); open(d + '/x', 'wb').write(b); return b
    for name, (c, want) in attacks.items():
        open(d + '/code', 'wb').write(c.b)
        r = subprocess.run([*H, 'run', text(main), d + '/code', '=1000000000', '--steps', '3000000000', '--allow', 'programs', '--allow', 'log', '--allow', 'random'], capture_output=True, timeout=60)
        said = (r.stdout + r.stderr).decode('latin1').strip().replace('\r', '').replace('\n', ', ')
        if want == 'refused': assert r.returncode == 1 and 'a power said no' in said, (name, said)
        elif want: assert r.returncode == 0 and said.startswith(want), (name, r.returncode, said[:300], want)
        else: assert (WINDOWS or r.returncode in (0, 1)) and len(r.stderr) < 300, (name, r.returncode, said[:300])
        print(f'{name:42} {said[:100] or "the whole command ended"}'); n += 1

    # [F1] Steps. A program that runs out takes nothing from its parent beyond what it was given.
    program('fn main() { loop { } }')
    for steps in (30000, 30001, 30002, 77777, 200000):
        assert 'no steps left' in go('fn main(x) { ' + STARTS + ' host(6, 7, c) n = 0 while n < 300000000 { n += 1 } return n }', d + '/x', '--steps', str(steps), status=1)
    # The steps of a program, those it starts and what is left always add up to the same.
    program('fn main(a) { m = number(a) n = 0 while n < m { n += 1 } return n }')
    left = [int(go('fn main(x, a) { ' + STARTS + f' host(6, 6, l) host(6, 5, x) host(6, 0, a) b = host(6, 7, c) return host(6, 9) }}', d + '/x', f'={k}', '--steps', '10000000')) for k in (10000, 11000, 60000)]
    assert [left[0] - x for x in left] == [0, 1000, 50000], left
    # What the receiver counts, the program that asks pays.
    open(d + '/big', 'wb').write(b'\x48\x01\xc0' * 3000 + b'\xc3')
    assert 'no steps left' in go('fn main(c) { ' + MOST + ' host(6, 6, l) i = 0 while i < 100 { host(6, 7, c) i += 1 } return i }', d + '/big', '--steps', '300000', status=1)
    # More code than a cell has room for.
    open(d + '/huge', 'wb').write(b'\x48\x01\xc0' * 6000000 + b'\xc3')
    assert 'a power said no' in go('fn main(c) { ' + MOST + ' host(6, 6, l) return host(6, 7, c) }', d + '/huge', status=1)
    # Powers count what they are handed and what they give: 1 + 16000 / 16 for each.
    assert 'no steps left' in go('fn main() { b = bytes(16000) i = 0 while i < 100 { host(6, 0, b) i += 1 } return i }'.replace('i = 0', MOST + ' host(6, 6, l) i = 0'), '--steps', '90000', status=1)
    assert go('fn main() { b = bytes(16000) i = 0 while i < 100 { host(6, 0, b) i += 1 } return i }'.replace('i = 0', MOST + ' host(6, 6, l) i = 0'), '--steps', '102000') == b'100\n'

    # [F2] Of the archive only code runs, never a program or a text.
    for part, runs in [(i, i in (0, 2, 4, 6)) for i in range(11)] + [(-1, 0), (1 << 32, 0), (0x100000002, 0)]:
        s = 'fn main() { ' + MOST + f' host(6, 6, l) return kind(host(6, 7, {part})) }}'
        assert (go(s) == b'1\n') if runs else ('a power said no' in go(s, status=1)), part

    # [F6] Nobody gives more than it has: memory, output, calls inside calls.
    b = program('fn main(a) { return len(bytes(number(a))) }')
    ask = 'fn main(x, a) { ' + STARTS + ' host(6, 0, a) if host(6, 7, c) == 0 { return host(6, 8) } return 0 - host(6, 8) & 255 }'
    assert go(ask, d + '/x', '=40000000', '--memory', '50000000') == b'40000000\n'
    assert int(go(ask, d + '/x', '=60000000', '--memory', '50000000')) == -37 & 255
    program('fn main(a) { return f(number(a)) } fn f(n) { if n == 0 { return 7 } return f(n - 1) }')
    assert go(ask, d + '/x', '=900') == b'7\n' and int(go(ask, d + '/x', '=1100')) == -38 & 255

    # A program that starts itself, until no cell is left: the command has the first, and three more can nest.
    itself = 'fn main(x) { ' + STARTS.replace('"\\0\\x84\\0"', '"\\x40\\x84\\0"').replace('host(6, 6, l) host(6, 5, x)', 'set8(l, 32, 64) host(6, 6, l) host(6, 5, x) host(6, 0, x)') + ' if host(6, 7, c) != 0 { return host(6, 8) & 255 } return 100 + host(6, 8) }'
    program(itself); assert go(itself, d + '/x') == b'139\n'

    # [G1] What a program leaves in a cell is not for the next one. Two programs, one process.
    program('fn main() { put("a secret of the first program") }')
    one, two = text('fn main(x) { ' + STARTS + ' return host(6, 7, c) }', 'one.txt'), text('fn main() { put("got: ", host(6, 10)) }', 'two.txt')
    asks = [{'jsonrpc': '2.0', 'id': i, 'method': 'tools/call', 'params': {'name': k, 'arguments': a}} for i, (k, a) in enumerate((('one', {'input_hex': open(d + '/x', 'rb').read().hex()}), ('two', {})))]
    said = run('mcp', one, two, '--allow', 'programs', stdin=b''.join(json.dumps(q).encode() + b'\n' for q in asks)).decode(); n += 1
    assert '"text":"0"' in said and 'secret' not in said and 'a power said no' in said, said

    # The same for its answer and for its code, which nil would run again.
    program('fn main() { return 133742 }')
    asks[0]['params']['arguments']['input_hex'] = open(d + '/x', 'rb').read().hex(); fresh = 'fn main() { ' + MOST + ' host(6, 6, l) '
    for s, want in ((fresh + 'put("kind ", decimal(kind(host(6, 8)))) }', '"text":"kind 0"'), (fresh + 'return host(6, 7, nil) }', 'a power said no')):
        text(s, 'two.txt'); said = run('mcp', one, two, '--allow', 'programs', stdin=b''.join(json.dumps(q).encode() + b'\n' for q in asks)).decode(); n += 1; assert want in said and '133742' not in said, said
    # Nor what is in the vector registers. One program fills them, the next one writes them to its output.
    fill, show = Code().li(0, 0x5345435245542121).store(0, 0x60000000).store(0, 0x60000008), Code().li(0, 0x60000100).store(0, 16)
    for i in range(16): fill.add(bytes([0xf3, 0x41 | i >> 3 << 2, 0x0f, 0x6f, 0x84 | (i & 7) << 3, 0x27]) + i32(0x60000000)); show.add(bytes([0xf3, 0x41 | i >> 3 << 2, 0x0f, 0x7f, 0x84 | (i & 7) << 3, 0x27]) + i32(0x60000000 + 16 * i))
    open(d + '/fill', 'wb').write(fill.ret().b); open(d + '/show', 'wb').write(show.ret().b)
    assert go('fn main(a, b) { ' + MOST + ' host(6, 6, l) if host(6, 7, a) != 0 { return -1 } host(6, 6, l) if host(6, 7, b) != 0 { return -2 } o = host(6, 10) return len(o) * 1000 + count(o, 0) }', d + '/fill', d + '/show') == b'256256\n'
    # A program that stops itself, seen by the one that started it: why, where, and its message, which is never output.
    program('fn main(a) { put("some output") if len(a) == 0 { stop("nothing", " here", 33) } if a[0] == 97 { stop(a) } return a[1] }')
    ask = 'fn main(x, a) { ' + STARTS + ' host(6, 0, a) e = host(6, 7, c) put(decimal(e), " ", decimal(host(6, 8) & 255), " ", host(6, 10)) return host(6, 8) >> 8 != 0 }'
    for a, want in ((b'', b'1 42 nothing here!'), (b'abc', b'1 42 abc'), (b'b', b'1 33 some output')): assert go(ask, d + '/x', '=' + a.decode(), status=1).encode() == want, a
    # A program gives no more than the other may use, and no more state than a program can keep.
    assert 'no memory left' in go('fn main() { ' + MOST + ' set8(l, 0, 1000) host(6, 6, l) host(6, 0, bytes(1001)) }', status=1)
    assert 'a power said no' in go('fn main() { ' + MOST + ' host(6, 6, l) host(6, 4, bytes(256)) }', status=1)

    # [F8] A power that refuses has changed nothing.
    os.mkdir(d + '/in'); open(d + '/in/a', 'w').write('precious')
    assert 'a power said no' in go('fn main() { write("a", 5) }', '--write', d + '/in', status=1) and open(d + '/in/a').read() == 'precious'
    assert 'a power said no' in go('fn main() { write("a\\0b", "new") }', '--write', d + '/in', status=1) and open(d + '/in/a').read() == 'precious'
    # Only the command writes files that can be run, or makes them of others.
    for s in ('host(4, "new", "#!", 1)', 'host(4, "a", "#!", 1)', 'host(6, 15, "a")'): assert 'a power said no' in go('fn main() { ' + s + ' }', '--write', d + '/in', status=1) and os.listdir(d + '/in') == ['a'] and open(d + '/in/a').read() == 'precious', s
    # Also with a folder to read, and with the power that leaves no second wall behind the gate.
    assert 'a power said no' in go('fn main() { host(6, 15, "a") }', '--read', d + '/in', powers=('programs', 'commands'), status=1)
    assert os.stat(d + '/in/a').st_mode & 0o111 == 0 or WINDOWS
    for w in ('""', '5', 'nil', 'list(1)'): assert 'humboldt: ' in go(f'fn main() {{ return len(command({w}, "")) }}', powers=('commands',), status=1)
    assert 'a power said no' in go('fn main() { return len(command("true", 5)) }', powers=('commands',), status=1)
    assert 'a power said no' in go('fn main() { write("a\\0", "new") }', '--write', d + '/in', status=1) and open(d + '/in/a').read() == 'precious'
    # Nothing stays open: more files, folders and commands than one process can have.
    lot = 'fn main() { i = 0 while i < 3000 { %s i += 1 } return i }'
    assert go(lot % 'if kind(read("a")) != 2 { return -1 } read("none") read("") if kind(write("b", "x")) != 1 { return -2 }', '--read', d + '/in', '--write', d + '/in') == b'3000\n'
    assert go('fn main() { ' + MOST + ' i = 0 while i < 3000 { host(6, 6, l) if kind(host(6, 12, "s", 0)) != 1 { return -1 } if kind(host(6, 12, "s", 1)) != 1 { return -2 } i += 1 } return i }', '--read', (os.mkdir(d + '/in/s'), d + '/in')[1], '--write', d + '/in') == b'3000\n'
    if not WINDOWS:
        # What the kernel says about a process that waits for its next line, with a program in its cell.
        p = subprocess.Popen([*H, 'serve', text('fn main(a) { put(a, "\\n") }')], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        p.stdin.write(b'x\n'); p.stdin.flush(); assert p.stdout.readline() == b'x\n'
        status, maps = open(f'/proc/{p.pid}/status').read(), open(f'/proc/{p.pid}/maps').read()
        assert 'Seccomp:\t2' in status and 'NoNewPrivs:\t1' in status, status
        access = [l.split()[1][:3] for l in maps.splitlines()]; assert not any('w' in a and 'x' in a for a in access), maps
        assert '[stack]' in maps and maps.count('r-xp') >= 4, maps
        # Its cell ran the translator before, with 100 KB of code. Nothing of that is left.
        code = [int(b, 16) - int(a, 16) for l in maps.splitlines() if ' r-xp ' in l and '[' not in l for a, b in [l.split()[0].split('-')]]; assert sum(code) < 150000, code; n += 4
        p.stdin.close(); assert p.wait(10) == 0
        # Less address space than it needs to start.
        import resource; r = subprocess.run([*H, 'version'], capture_output=True, preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))); assert r.returncode == 70 and b'cannot run here' in r.stderr and not r.stdout, r; n += 1
        # A command that writes more than fits is waited for, and so is one that fails.
        p = subprocess.Popen([*H, 'run', text('fn main() { i = 0 while i < 40 { command("sh\\0-c\\0exit 3", "") i += 1 } log("now\\n") i = 0 while i < 300000000 { i += 1 } }'), '--allow', 'commands', '--allow', 'log'], stderr=subprocess.PIPE)
        assert p.stderr.readline() == b'now\n'; kids = subprocess.run(['ps', '--ppid', str(p.pid), '-o', 'stat='], capture_output=True, text=True).stdout; p.kill(); p.wait(); assert not kids.strip(), kids; n += 1
        # What it has open is not for the commands it starts: they see their input, output and errors, and here the folder ls reads.
        assert go('fn main() { o = command("ls\\0/proc/self/fd", "input") put(o[0 : len(o) - 1]) }', '--read', d, '--write', d, powers=('commands',)) == b'0\n1\n2\n3\n'
        assert 'no memory left' in go('fn main() { return len(command("head\\0-c\\05000000\\0/dev/zero", "")) }', '--memory', '1000000', powers=('commands',), status=1)
        assert 'Seccomp' in open('/proc/self/status').read()
done(n, 84 if WINDOWS else 92, 'attacks and uses of powers as expected')
