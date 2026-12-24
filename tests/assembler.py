#!/usr/bin/env python3
"""The assembler, src/as.hb, against GNU as.

usage: tests/assembler.py COMMAND [ROUNDS] [SEED]     needs as and objcopy (GNU binutils)
where COMMAND is for example ./humboldt

Every form in the table of as.hn, with each width and all pairs of registers, with memory in all shapes and with numbers
at the edges. Then random texts with jumps, labels, numbers and macros, and damaged lines of the gates: a line that both
take must give the same bytes. Then lines that are wrong: each must be refused with its place and a reason."""
import os, random, re, subprocess, sys, tempfile
from common import H, ROOT, done
S = ROOT + '/src/'
ROUNDS = int(sys.argv[2]) if len(sys.argv) > 2 else 400
R = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 1)
D = tempfile.TemporaryDirectory(); d = D.name

def ours(text, *more):
    with open(d + '/t.s', 'w') as f: f.write(text)
    r = subprocess.run([*H, 'run', S + 'as.hb', '=t.s', *more, '--read', d, '--steps', '1000000000000', '--memory', '1000000000'], capture_output=True, timeout=600)
    # A program that the machine stops says so in another way than one that refuses its input.
    assert r.returncode == 0 or r.returncode == 1 and not r.stderr and re.match(rb'[^\n]*, line \d+: ', r.stdout), (text[:300], r)
    return r.stdout if r.returncode == 0 else None, r.stdout.decode(errors='replace') if r.returncode else ''
def gnu(text):
    with open(d + '/g.s', 'w') as f: f.write('.intel_syntax noprefix\n' + text)
    r = subprocess.run(['as', '--64', '-mindex-reg', '-o', d + '/g.o', d + '/g.s'], capture_output=True, text=True)
    if r.returncode or 'Warning' in r.stderr: return None, r.stderr
    subprocess.run(['objcopy', '-O', 'binary', '-j', '.text', d + '/g.o', d + '/g.b'], check=True)
    # What still needs a linker is not comparable.
    if b'R_X86' in subprocess.run(['objdump', '-r', d + '/g.o'], capture_output=True).stdout: return None, 'relocations'
    with open(d + '/g.b', 'rb') as f: return f.read(), ''
def each(lines, what):
    """The same bytes for each of many lines without labels? Each gets 16 bytes of its own."""
    text = ''.join(f'{l}\n.balign 16, 0xcc\n' for l in lines)
    g, e = gnu(text)
    if g is None:
        n = [(int(x) - 2) // 2 for x in re.findall(r'g\.s:(\d+):', e)]; sys.exit(f'{what}: GNU as refuses {[lines[i] for i in n[:12]]} {e[:600]}')
    o, e = ours(text)
    if o is None: n = int(re.search(r'line (\d+)', e)[1]); sys.exit(f'{what}: refused: {lines[(n - 1) // 2]}: {e}')
    if o != g:
        n = [i for i in range(len(lines)) if o[16 * i:16 * i + 16] != g[16 * i:16 * i + 16]]
        sys.exit(f'{what}: {len(n)} of {len(lines)} differ: ' + '\n'.join(f'{lines[i]:40} as {g[16*i:16*i+16].hex()} here {o[16*i:16*i+16].hex()}' for i in n[:20]))
    return len(lines)

# ---- Every form
source = open(S + 'as.hn').read()
names_of = lambda item: re.search(rf'data {item} = "(.*?)"', source, re.S)[1]
G = names_of('REGISTERS').split(); G = [G[i:i + 16] for i in range(0, len(G), 16)]
REG = {64: G[0], 32: G[1], 16: G[2], 8: G[3], 128: G[4]}; HIGH = G[5][4:8]
CONDITIONS = names_of('CONDITIONS').split('\\0')[:-1]
PTR = {8: 'byte', 16: 'word', 32: 'dword', 64: 'qword', 128: 'xmmword'}
WIDTH = {'b': [8], 'w': [16], 'd': [32], 'q': [64], 'g': [8, 16, 32, 64], 'z': [16, 32, 64], 'y': [32, 64], 'h': [16, 32], 'i': [8, 16, 32], 'p': [16, 64], 'n': [16, 32, 64]}
def shape(i=None):
    """An address. i chooses its form, otherwise chance."""
    b, x = R.choice(G[0]), R.choice([r for r in G[0] if r != 'rsp']); k = R.choice((1, 2, 4, 8))
    v = R.choice((1, -1, 127, 128, -128, -129, 4096, 0x7fffffff, -0x80000000, R.randrange(-300, 300), R.randrange(-1 << 31, 1 << 31)))
    n = f'{"+" if v >= 0 else "-"} {abs(v) if R.random() < .5 else hex(abs(v))}'
    return ('[%s]' % (b, f'{b} {n}', f'{b} + {x}*{k}', f'{b} + {x}*{k} {n}', f'{x}*{k} {n}', f'{x}*{k}', f'rip {n}', f'{b} + {x}', f'{b} + riz*{k} {n}', hex(abs(v) & 0x7fffffff))[R.randrange(10) if i is None else i])
def number(kind, n):
    m = min(n or 16, 32); a, b = {'i8': (-128, 127), 'u8': (0, 255), 'iw': (0, 65535)}.get(kind, (-(1 << m - 1), (1 << m) - 1 if n < 64 else (1 << 31) - 1))
    if kind == 'iv' and n == 64: a, b = -1 << 63, (1 << 64) - 1
    s = {a, b, 0, 1, -1, 127, 128, -128, -129, 255, 256, 32767, 32768, 65535, (1 << m) - 1, (1 << m) - 128, (1 << m) - 129, (1 << m - 1) - 1, 1 << m - 1, R.randint(a, b), R.randint(a, b)}
    return [str(v) if R.random() < .5 or v < 0 else hex(v) for v in sorted(s) if a <= v <= b]
def lines_of(name, code, kinds, width):
    letter = next((c for c in width if c in WIDTH), ''); second = next((int(c) * 8 for c in width if c.isdigit()), 0)
    vector = next((8 << 'BWDQX'.index(c) for c in width if c in 'BWDQX'), 0); con = code.split()[1:]
    for n in WIDTH.get(letter, [0]):
        def values(k, i):
            w = second if second and i == 1 else n
            regs = {'reg': lambda: REG[w], 'low': lambda: REG[w], 'both': lambda: REG[w], 'acc': lambda: [REG[w][0]], 'xreg': lambda: REG[128], 'seg': lambda: G[6][:2] + G[6][2:6] if i else ['ds', 'es', 'ss', 'fs', 'gs'],
                'cr': lambda: ['cr0', 'cr2', 'cr3', 'cr4', 'cr8'], 'dr': lambda: ['dr0', 'dr7'], 'cl': lambda: ['cl'], 'dx': lambda: ['dx'], 'one': lambda: ['1'], 'rm': lambda: [] if 'm' in con else REG[w], 'xrm': lambda: [] if 'm' in con else REG[128]}
            if k in regs: return regs[k]() + (HIGH if k in ('reg', 'rm', 'low') and w == 8 and not (k == 'rm' and 'm' in con) else [])
            return number(k, n)
        def memory(k, i, bare):
            w = (second if second and i == 1 else n) if k == 'rm' else vector
            return ('' if bare or not w else PTR[w] + ' ptr ') + shape()
        lists = [values(k, i) for i, k in enumerate(kinds)]; two = [k for k in kinds if k in ('reg', 'rm', 'xreg', 'xrm', 'seg', 'cr', 'dr', 'low', 'both')]
        if all(lists):
            if len(two) == 2:
                a, b = (i for i, k in enumerate(kinds) if k in two)
                for x in lists[a]:
                    for y in lists[b]:
                        if {x, y} & set(HIGH) and any(r in REG[64] + REG[8][4:] or r[-1] in 'dwb' and r[0] == 'r' for r in (x, y)): continue
                        yield f'{name} ' + ', '.join(x if i == a else y if i == b else R.choice(lists[i]) for i in range(len(kinds)))
            else:
                for i, k in enumerate(kinds):
                    for x in lists[i]: yield f'{name} ' + ', '.join(x if j == i else R.choice(lists[j]) for j in range(len(kinds)))
                if not kinds: yield name
        # the numbers with memory and with several registers, and each shape of memory
        spot = next((i for i, k in enumerate(kinds) if k in ('rm', 'xrm')), None)
        if spot is not None and 'r' not in con:
            sized = letter == '' or any(k in ('reg', 'acc', 'seg', 'cr') for k in kinds) and not (second and second < 32) or kinds[spot] == 'xrm' or len(WIDTH[letter]) == 1 or letter == 'p'
            others = [i for i in range(len(kinds)) if i != spot]
            for t in range(24):
                yield f'{name} ' + ', '.join(memory(k, i, sized and t % 2 and name != 'crc32') if i == spot else R.choice(lists[i]) for i, k in enumerate(kinds) for _ in (0,))
            for i in others:
                for x in lists[i]:
                    yield f'{name} ' + ', '.join(memory(k, j, 0) if j == spot else x if j == i else R.choice(lists[j]) for j, k in enumerate(kinds))
rows = []; names = ''
for l in names_of('TABLE').strip('\n').split('\n'):
    a, code, kinds, width = l.split('|')
    names = a.split() or names; rows.append((names, code.strip(), kinds.strip().split(',') if kinds.strip() else [], width.strip()))
checked = forms = 0; lines = []
def flush():
    global checked, lines
    if lines: checked += each(lines, 'forms')
    lines = []
for names, code, kinds, width in rows:
    if 'j8' in kinds or 'j4' in kinds or 'prefix' in code: continue
    for name in names:
        if name == '.': continue
        forms += 1
        for n in ([name + c for c in CONDITIONS] if '+c' in code else [name]):
            new = [re.sub(r'\[.*\]', '[rbx + 5]', l) if set(HIGH) & set(re.split(r'\W+', l)) else l for l in lines_of(n, code, kinds, width)]
            if '+c' in code and n != name + 'o' and n != name + 'g': new = R.sample(new, 12)
            assert new, (name, code)
            lines += new
            if 'lock' in code.split(): lines += [f'lock {l}' for l in R.sample([l for l in new if '[' in l], 12)]
            if 'rep' in code.split() and n != 'ret': lines += [f'{p} {n}' for p in ('rep', 'repne')]
            for p in ('{rex}', '{disp8}', '{disp32}'):
                more = R.sample(new, min(8, len(new)))
                if p == '{rex}': lines += [f'{p} {l}' for l in more if not any(h in re.split(r'\W+', l) for h in HIGH)]
                else: lines += [f'{p} {l}' for l in (re.sub(r'\[.*\]', f'[{R.choice(G[0])} + {R.choice(G[0][5:])}*2 + {R.randrange(-128, 128)}]', l) for l in more) if '[' in l and not set(HIGH) & set(re.split(r'\W+', l))]
    if len(lines) > 60000: flush()
flush()
# every address there is with one distance of each size
for v in ('', ' + 5', ' - 129', ' + 0x7fffffff'):
    lines += [f'lea rcx, [{b}{v}]' for b in G[0]] + [f'mov [{b} + {x}*{k}{v}], r9d' for b in G[0] for x in G[0] if x != 'rsp' for k in (1, 2, 4, 8)] + [f'add r9b, [{x}*{k}{v}]' for x in G[0] if x != 'rsp' for k in (1, 2, 4, 8)]
    lines += [f'movups xmm9, [{b} + {x}{v}]' for b in G[0] for x in G[0] if (b, x) != ('rsp', 'rsp')] + [f'mov al, [{b} + riz*{k}{v}]' for b in G[0] for k in (1, 2, 4, 8)]
flush()
print(f'{forms} forms, {checked} lines: the same bytes')

# ---- Random texts
def same(text, what):
    g, e = gnu(text); o, m = ours(text)
    if g is None or o != g:
        with open('/tmp/assembler-differs.s', 'w') as f: f.write('.intel_syntax noprefix\n' + text)
        k = next((i for i in range(min(len(o or b''), len(g or b''))) if o[i] != g[i]), None)
        sys.exit(f'{what}: /tmp/assembler-differs.s: as {len(g or b"")} bytes {e[:500]}, here {len(o or b"")} {m[:300]}, first difference at {k}')
FILL = ['nop', 'mov rax, [rbx + 5]', 'mov eax, 5', 'mov rax, 0x123456789a', 'xor eax, eax', 'mov dword ptr [rax + rbx*4 + 0x100], 7', 'add r9, 300', 'ret', 'push r12']
def jumps(size):
    """Jumps that nearly reach, so that one that grows makes others grow."""
    n = size // 4 + 2; out = []; where = sorted(R.randrange(size) for _ in range(n)); k = 0; numbered = [R.randrange(10) for _ in range(n)]
    reach = R.choice((12, 30, 60)); lined = R.random() < .3; sections = R.random() < .2
    for i in range(size):
        while k < n and where[k] == i:
            out.append(f'L{k}:' if R.random() < .7 else f'L{k}: {numbered[k]}:'); k += 1
        r = R.random()
        if r < .55:
            near = [j for j in range(n) if abs(where[j] - i) <= reach] or [0]; t = R.choice(near) if R.random() < .97 else R.randrange(n)
            op = R.choice(['jmp'] * 3 + ['call'] + ['j' + c for c in CONDITIONS])
            out.append((R.choice(['{disp32} ', '']) if R.random() < .05 and op != 'call' else '') + f'{op} L{t}' + (R.choice([' + 1', ' - 3', ' + 40']) if R.random() < .04 else ''))
        elif r < .6: t = R.randrange(n); out.append(R.choice([f'lea rax, [rip + L{t} + 4]', f'mov ecx, OFFSET L{t} - L0', f'cmp byte ptr [rip + L{t}], 5', f'mov dword ptr [rip + L{t}], 500', f'.long L{t} - L1, L1 - L{t}', f'movdqu xmm9, [rip + L{t}]', f'.quad (L{t} - L0) / 2 * 3 + 1']))
        elif r < .63 and lined: out.append(R.choice(['.balign 16', '.balign 8', '.p2align 4' if False else '.balign 32', '.byte 1, 2, 3', '.balign 4, 0xcc']))
        else: out.append(R.choice(FILL))
    while k < n: out.append(f'L{k}:'); k += 1
    return '\n'.join(out) + '\nnop\n'
def numeric(size):
    """Labels of one digit, before and after."""
    out = ['1: 2: 3: nop']
    for i in range(size): out.append(R.choice([f'{R.randrange(1, 4)}:', f'{R.randrange(1, 4)}: ' + R.choice(FILL), f'j{R.choice(CONDITIONS)} {R.randrange(1, 4)}{R.choice("bf")}', f'jmp {R.randrange(1, 4)}{R.choice("bf")}', f'lea rdx, [rip + {R.randrange(1, 4)}{R.choice("bf")}]', '.fill %d' % R.randrange(60)] + FILL[:4]))
    return '\n'.join(out + ['1: 2: 3: ret']) + '\n'
def value(deep):
    r = R.random()
    if deep == 0 or r < .25: return R.choice([str(R.randrange(100)), hex(R.randrange(1 << 32)), 'ONE', 'BIG', "'a'", "'\\\\'", "'\\n'", str(R.randrange(1 << 40))])
    if r < .4: return R.choice('-~') + value(deep - 1)
    if r < .6: return '(' + value(deep - 1) + ')'
    o = R.choice(['+', '-', '*', '|', '&', '^', '+', '-', '*', '==', '<', '>', '<=', '>=', '!=', '&&', '||', '/', '%', '<<', '>>'])
    if o in ('/', '%'): return f'({value(deep - 1)}) {o} {R.randrange(1, 50)}'
    if o in ('<<', '>>'): return f'({value(deep - 1)}) {o} {R.randrange(0, 40)}'
    return f'{value(deep - 1)} {o} {value(deep - 1)}'
def values(size): return '.set ONE, 1\n.set BIG, 0x1234567890\nTWO = ONE + 1\n' + ''.join(f'.quad {value(R.randrange(5))}\n' for _ in range(size))
MACROS = r'''.macro twice a b
    \a \b
    \a \b
.endm
.macro named name:vararg
    .irp n, \name
x_\n: .asciz "\n"
    .long x_\n - .
    .endr
.endm
.macro down n
    .if \n
    push \n
    down \n-1
    .endif
.endm
'''
def macros(size):
    out = [MACROS]; n = 0
    for i in range(size):
        r = R.randrange(9); n += 1
        out.append([lambda: f'twice push r{R.randrange(8, 16)}', lambda: f'twice "mov eax,", {R.randrange(1000)}   # and more', lambda: f'named a{n}, b{n}, c{n}', lambda: f'down {R.randrange(6)}',
            lambda: f'.rept {R.randrange(5)}\n  nop\n  .irp r, eax, ebx, r9d\n  xor \\r, \\r\n  .endr\n.endr\n.irp q, a b, c\n\\q\\()_{n}: jmp \\q\\()_{n}\n.endr', lambda: f'.ifdef S{R.randrange(9)}\n  nop\n.else\n  .ifndef S1\n  .byte 1\n  .else\n  .byte 2\n  .endif\n.endif',
            lambda: f'.set S{R.randrange(9)}, {n}', lambda: f'.if {n} > {R.randrange(size)}\n.word {n}\n.endif', lambda: f'.ascii "a\\"b\\\\ # \\t\\101\\x41", "/* no */" /* yes */ # "'][r]())
    return '\n'.join(out) + '\n'
for i in range(ROUNDS):
    same(jumps(R.choice((20, 60, 200, 600))), 'jumps'); same(numeric(R.choice((10, 100))), 'numbered labels'); same(values(40), 'numbers'); same(macros(30), 'macros')
print(f'{4 * ROUNDS} random texts: the same bytes')
