#!/usr/bin/env python3
"""The assembler, src/as.hb, against GNU as.

usage: tests/assembler.py COMMAND [ROUNDS] [SEED]     needs as, ld and objcopy (GNU binutils)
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
            if n != 'lea':
                more = [l for l in new if '[' in l]
                lines += [('lock ' if 'lock' in code.split() and R.random() < .3 else '') + l.replace('[', R.choice(('fs:[', 'gs:[', 'FS:[', 'gs: [')), 1) for l in R.sample(more, min(8, len(more)))]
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

# Versions of GNU as fill a gap with different instructions that do nothing. as.hb does it as 2.42 does. If this one does it
# otherwise, the gates show that as well (tests/assembly.py), or do not have such gaps, and random texts leave gaps in code out.
def fills(n): t = '.byte 1\n' * (64 - n) + '.balign 64\nret\n'; return gnu(t)[0], ours(t)[0]
OTHER = [n for n in range(1, 64) if len(set(fills(n))) > 1]; version = subprocess.run(['as', '--version'], capture_output=True, text=True).stdout.split('\n')[0]
if OTHER: g, o = fills(OTHER[0]); assert len(g) == len(o) and g[:64 - OTHER[0]] == o[:64 - OTHER[0]] and g[-1:] == o[-1:]; print(f'{version} fills gaps of {OTHER[0]} bytes and {len(OTHER) - 1} other lengths in another way: {g[64 - OTHER[0]:-1].hex()}, here {o[64 - OTHER[0]:-1].hex()}')
def gap(n): return f'.balign {n}, 0xcc' if OTHER else f'.balign {n}'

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
        elif r < .63 and lined: out.append(R.choice([gap(16), gap(8), gap(32), gap(512), '.byte 1, 2, 3', '.balign 4, 0xcc']))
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
def linked():
    """Two or three sections with addresses in each other, and a script that places them."""
    n = R.randrange(3, 30); names = [f'{s}{i}' for s in 'TD' for i in range(n)] + ['OUTER', 'BEHIND', 'LONG']; o = lambda: R.choice(['', f' + {R.randrange(300)}', f' - {R.randrange(300)}'])
    any_ = lambda: R.choice(names) + o()
    code = ''.join(f'T{i}: ' + '\n'.join(R.choice([lambda: f'lea rax, [rip + {any_()}]', lambda: f'mov r9d, OFFSET {any_()}', lambda: f'mov rdx, OFFSET {any_()}', lambda: f'push OFFSET {any_()}', lambda: f'mov ecx, [rbx + {any_()}]', lambda: f'add dword ptr [rip + {any_()}], {R.choice((5, 500))}',
        lambda: f'cmp byte ptr [rcx*8 + {any_()}], 7', lambda: f'jmp T{R.randrange(n)}', lambda: f'jz T{R.randrange(n)}', lambda: f'call T{R.randrange(n)}', lambda: gap(8)])() for _ in range(R.randrange(9))) + '\n' for i in range(n))
    data = ''.join(f'D{i}: ' + '\n'.join(R.choice([lambda: f'.quad {any_()}, 5', lambda: f'.long {any_()}', lambda: f'.quad D{R.randrange(n)} - D{i}', lambda: f'.byte {R.randrange(256)}', lambda: '.balign 16', lambda: f'.asciz "{i}"'])() for _ in range(R.randrange(4))) + '\n' for i in range(n))
    text = f'.text\n{code}.data\n{data}.text\nret\n' + ('.section .more, "a"\n.long 1, T1\n' if R.random() < .5 else '')
    script = f"""/* places */ SECTIONS {{ . = {R.choice(("288", "0x1000", "0x7ff000"))}; .text : {{ *(.text) {R.choice(("", ". = ALIGN(256);", ". = . + 100;"))} }} OUTER = {R.choice(("0x10008", ". + 4", ". - 0x10"))};
      . = {R.choice((". + 0x1000", "ALIGN(4096)", "0x900000"))}; .data : {{ *(.data) }} .more : {{ *(.more) }} BEHIND = ALIGN(64); LONG = 0x300 + SIZEOF(.data) * 2; }}"""
    with open(d + '/t.ld', 'w') as f: f.write(script)
    with open(d + '/g.s', 'w') as f: f.write('.intel_syntax noprefix\n' + text)
    subprocess.run(['as', '--64', '-o', d + '/g.o', d + '/g.s'], check=True); o, m = ours(text, '=t.ld')
    # An address below 0 has no 32 bits for ld.
    if subprocess.run(['ld', '--no-warn-rwx-segments', '-z', 'noexecstack', '-e', '0', '-T', d + '/t.ld', d + '/g.o', '-o', d + '/g.elf'], capture_output=True).returncode: return 0
    subprocess.run(['objcopy', '-O', 'binary', d + '/g.elf', d + '/g.b'], check=True); g = open(d + '/g.b', 'rb').read()
    if o != g:
        with open('/tmp/assembler-differs.s', 'w') as f: f.write('.intel_syntax noprefix\n' + text + '# ' + script)
        sys.exit(f'linked: /tmp/assembler-differs.s: as and ld {len(g)} bytes, here {len(o or b"")} {m[:300]}, first difference at {next((i for i in range(min(len(o or b""), len(g))) if o[i] != g[i]), None)}')
    return 1
together = sum(linked() for i in range(ROUNDS)); assert together > ROUNDS * .8
print(f'{together} linked texts: the same bytes')

# ---- Wrong lines. What the message has to say, and lines it has to say it about. ^ before one: GNU as takes it.
WRONG = r'''
no such instruction
mvo rax, rbx | moov eax, 5 | j L | jx L | cmov eax, ebx | cmovq rax, rbx | set al | setzz al | ^ vaddps ymm0, ymm1, ymm2 | addl eax, 5 | movl eax, ebx | ^ xorq rax, rax | mov64 rax, 5 | enterr | fld1 qword ptr [rax] | 9mov eax, 5 | call_ L | jmpq L | syscal | lock ad [rax], ecx
these operands do not go together
mov 5, eax | je eax | mov [rax], [rbx] | mov eax | mov | mov eax, ebx, ecx | add [rax], [rbx] | lea eax, ebx | lea eax, 5 | lea [rax], eax | push 5, 6 | push | pop 5 | xchg eax, 5 | test eax | inc | inc 5 | ^ inc eax, ebx | ret eax | nop eax, ebx | cqo rax | syscall 5 | jmp | call | call L, L | shl eax, ebx | shl eax, dl | shl eax, 5, 6 | ^ shld eax, ebx | shld eax, ebx, dl | movzx eax | movzx [rax], al | bswap | bswap [rax] | setne | setne al, bl | cmove [rax], eax | cmove eax, 5 | bt eax | bsf [rax], eax | imul | imul [rax], eax | ^ imul eax, ebx, ecx | imul eax, [rax], ebx | mul 5 | mul eax, ebx | div 7 | not 5 | neg eax, 5 | movaps xmm0, eax | movaps eax, xmm0 | movaps [rax], [rbx] | pxor xmm0, 5 | pxor [rax], xmm0 | pxor eax, eax | movd xmm0, xmm1 | movd [rax], [rbx] | pmovmskb xmm0, eax | pmovmskb eax, [rax] | pshufd xmm0, xmm1 | pshufd [rax], xmm0, 5 | ^ movq rax, rbx | in ebx, dx | in al, cx | out dx, bl | out 5, 6 | mov cr0, 5 | mov cr0, [rax] | mov cs, 5 | lgdt eax | lgdt 5 | rdrand [rax] | cmpxchg eax, [rbx] | cmpxchg eax | xadd eax, 5 | cpuid eax | movntdq xmm0, [rax] | movsb al | rep movsb al | movups [rax], 5 | movabs [rax], rbx | movabs rax | ^ retfq 5 | int | int eax | psrlw [rax], 5 | cvtsi2sd eax, xmm0 | fxsave rax | invlpg rax | ltr 5 | bts eax, xmm0 | xchg [rax], [rbx] | xchg xmm0, xmm1 | adc 1, 2 | sbb eax, xmm1
differ in width
mov eax, rbx | mov rax, ebx | mov al, bx | mov ax, bl | add eax, bl | add rax, r8d | cmp r9w, r10d | xchg eax, rbx | test al, ecx | mov eax, qword ptr [rax] | mov qword ptr [rax], ebx | add byte ptr [rax], ecx | cmove eax, rbx | bsf eax, bx | shld eax, rbx, 5 | cmpxchg [rax + 1 * 5], eax ~ xadd eax, rbx | xadd word ptr [rax], cl | imul eax, rbx | imul ax, ebx, 5 | adc r8b, r9 | popcnt rax, ecx | or bpl, si
no form of this width
movzx al, bl | bswap ax | push eax | push dword ptr [rax] | pop ebx | call eax | ^ jmp dword ptr [rax] | ^ jmp ax | lea al, [rax] | cmove al, bl | bt al, 5 | setne eax | setne dword ptr [rax] | movd xmm0, ax | cvtsi2sd xmm0, ax | imul al, bl | popcnt al, bl | shld al, bl, 5 | movnti [rax], ax | in rax, dx | ^ movmskps rax, xmm0
how wide is it
mov [rax], 5 | add [rax + 8], 1 | inc [rax] | not [rbx] | neg [rbx] | shl [rax], 1 | shl [rax], cl | cmp [rip + 5], 0 | movzx eax, [rax] | movsx rax, [rbx] | test [rax], 1 | mul [rax] | idiv [rcx] | bts [rax], 5 | and [r15 + riz + 4], 1 | cvtsi2sd xmm0, [rax] | crc32 eax, [rax]
does not fit
mov al, 256 | ^ mov al, -129 | mov ax, 65536 | ^ mov ax, -32769 | mov eax, 0x100000000 | ^ mov eax, -2147483649 | add rax, 0x80000000 | add rax, 0xffffffff | cmp al, 500 | add eax, 0x1ffffffff | push 0x80000000 | and rcx, 0xfffffffff | mov qword ptr [rax], 0x80000000 | shl eax, 256 | ret 65536 | int 256 | out 256, al | pshufd xmm0, xmm1, 256 | imul rax, rbx, 0x80000000 | bt eax, 300 | mov eax, [rax + 0x80000000] | mov eax, [rax - 0x80000001] | lea rax, [rip + 0x100000000] | ^ mov eax, [0x80000000] | ^ {disp8} mov eax, [rax + 128]
write OFFSET
^ mov eax, L | ^ add rbx, L | ^ cmp L, 5 | ^ push L | ^ mov [rax], L
expected a label
jmp 5 | je 0x1000 | ^ call 7 | jmp LATER - L
nothing has this name
^ mov eax, NOWHERE | jmp nowhere | ^ mov eax, [rax + NOWHERE] | ^ .long NOWHERE | ^ lea rax, [rip + nowhere] | jz L_ | ^ mov eax, OFFSET Nowhere + 5 | ^ .quad L - nowhere | ^ sub rsp, UNKNOWN
no such label
jmp 9f | jne 8b | jmp 7b | mov eax, [rip + 5f] | jmp 1f
twice
L: | ^ .set CONSTANT, L | ^ here: here: | ^ .set again, L ~ .set again, L + 1
name of a register
^ rax: | ^ al: | ^ .set ecx, 5 | ^ xmm3: | ^ r8d: | ^ R8D:
one digit
^ 10: | 1a: | ^ 123: | 0x5:
an address is made of 64-bit registers
^ mov eax, [ebx] | mov eax, [rax + ecx] | mov eax, [ax] | mov eax, [rax + xmm0] | mov eax, [al + 5] | ^ lea rax, [r8d + 5] | mov eax, [rbx + cr0] | mov eax, [ds + 5]
multiplied by 1, 2, 4 or 8
mov eax, [rbx*3] | lea rax, [rax + rcx*5] | lea rax, [rcx*0] | lea rax, [rcx*16 + 5] | lea rax, [rcx*-1] | lea rax, [rbx + rcx*9]
one register and one more
mov eax, [rax + rbx + rcx] | lea rax, [rax*2 + rbx*2] | mov eax, [rsp*2] | mov eax, [rax + rsp*2] | mov eax, [rsp + rsp] | mov eax, [rax*2 + rsp + rcx] | lea rax, [rsp*1 + 5]
rip goes with
mov eax, [rip + rax] | mov eax, [rax + rip] | lea rax, [rip + rbx*2] | lea rax, [rip + rip]
cannot be part of a number
mov eax, [rax - rbx] | mov eax, 5 + rax | ^ mov eax, [8*rcx] | .long eax | .if rcx ~ .endif
expected + or - or ]
mov eax, [rax | mov eax, [rax + 5 | mov eax, [rax rbx] | mov eax, [rax * 2 : 5] | mov eax, [rax + 5, 6]
expected a number or a name
mov eax, | ^ nop ; nop | mov eax, [] | mov eax, [rax +] | mov eax, 5 + | mov eax, () | ^ .long | .long 5, | add , eax | mov eax,, ebx | mov eax, * 5 | .set FIVE, | FIVE = | ^ .balign
expected )
mov eax, (5 | .long (1 + (2) | mov eax, [rax + (5] | .quad ((((1)))
this is too much
mov eax, 5 6 | .long 5 5 + , | mov eax, rax + 5 | ret 5 5 | mov eax, ebx ecx | .long 5 5 | ^ mov eax, [rax][rbx] | ^ mov eax, [rax] + 5 | .balign 8 8 | jmp L L | .text 5 6 | ^ .asciz "a" "b"
no number of up to 64 bits
mov eax, 0xzz | ^ mov eax, 5h | .quad 0x10000000000000000 | ^ .quad 18446744073709551616 | .long 12ab | mov eax, 5h7 | .quad 99999999999999999999999 | .long 0x5g | mov eax, 1.5
would be octal
^ mov eax, 010 | ^ .long 0777 | .byte 08
after a backslash
^ .ascii "\q" | ^ .byte '\q' | ^ .ascii "\8" | ^ .ascii "\ "
all hexadecimal digits
^ .ascii "\x123" | ^ .ascii "\xg"
write a character
^ .byte 'a | .byte 'ab' | ^ .byte '' | .byte '
does not end in its line
.ascii "abc | .ascii "abc\" | .ascii " | nop /* and
expected a text in quotes
.ascii abc | .ascii | .ascii 5 | ^ .ascii "a", | .include 5 | .include linux.s | .asciz 'a'
cannot be read
.include "nothing.s" | .include "../t.s" | .include ""
more bits than its place
^ .byte 256 | ^ .byte -129 | ^ .word 65536 | ^ .short -32769 | ^ .long 0x100000000 | ^ .long 5, -2147483649 | ^ .fill 2, 2, 70000
more than 8 bits
^ .fill 5, 1, 256 | ^ .zero 5, 300 | ^ .balign 8, 256
no such directive
.foo | .proc | .quadd 5 | . | .align8 | .ifdeff X
a power of two
^ .balign 3 | ^ .balign 0 | ^ .balign -8 | ^ .balign 0x20000 | ^ .align 12
expected a number of bytes
^ .zero -1 | ^ .fill 0x10000000 | ^ .skip 0x7fffffffffffffff
has 1, 2, 4 or 8 bytes
^ .fill 5, 3, 1 | ^ .fill 5, 0, 1 | ^ .fill 5, 16
must not depend on labels
^ .zero LATER - L | .rept L ~ .endr | .if LATER ~ .endif | ^ .balign L
expected .endif
.ifdef X | .if 1 | .ifndef X | .if 0 | .if 1 ~ .else | .if 0 ~ .if 1 ~ .endif
nothing began that
.endif | .else
a second .else
.if 1 ~ .else ~ .else ~ .endif | .if 0 ~ .else ~ .endif ~ .if 1 ~ .else ~ .else ~ .endif
expected .endm
.macro m | .macro m a ~ nop | .macro m ~ .macro n ~ .endm
expected .endr
.rept 5 | .irp x, 1, 2 | .rept 2 ~ .rept 3 ~ .endr
no such directive
.endm | .endr
too many values
.macro m ~ .endm ~ m 5 | .macro m a b ~ .endm ~ m 1, 2, 3
already a macro
.macro m ~ .endm ~ .macro m ~ .endm
more than 60 deep
.macro m ~ m ~ .endm ~ m
expected a name
.ifdef | .set | .equ , 5 | .irp ~ .endr | .macro m [ ~ .endm
expected the name
.macro | .section | ^ .section "x"
expected ,
.set FIVE | .set FIVE 5 | .equ FIVE = 5
does not begin with a digit
.set 5, 6 | 5 = 6 | .equ 1x, 5
repeated 0 to 65536
^ .rept -1 ~ .endr | ^ .rept 100000 ~ .endr
divides by zero
^ .long 5 / 0 | ^ .long 5 % (3 - 3) | mov eax, 1 / 0
shifted by 0 to 63
^ .long 1 << 64 | ^ .long 1 >> -1 | ^ mov eax, 5 << 100
an address can only be added to
.long L * 2 | mov eax, OFFSET L / 2 | .long ~L | .long L \| L
an address plus an address
.long L + L | mov eax, OFFSET -L | .long 5 - L | lea rax, [rip + L + L]
does not fit here
^ .byte L + 500 - LATER | .word LATER - L + 70000 | mov al, OFFSET LATER - L + 300
lock goes only
lock mov [rax], eax | lock add eax, ebx | lock nop | lock cmp [rax], eax | lock lea eax, [rax] | lock inc eax | lock bt [rax], eax | lock movsb | lock jmp L | lock add rax, [rbx]
rep and repne go only
rep add eax, 5 | rep mov eax, ebx | repne pxor xmm0, xmm1 | rep call L | ^ rep nop
only one of lock
rep rep movsb | lock rep movsb | rep lock add [rax], eax | repne repe scasb
do not go with 64 bits
mov ah, r8b | add r9b, ch | mov ah, sil | mov byte ptr [r8], ah | movzx rax, ah | ^ {rex} mov ah, 5 | xchg spl, bh
expected disp8, disp32 or rex
{vex} mov eax, 5 | {} nop | {disp16} jmp L | {5} nop
expected }
{rex mov eax, ebx | {disp8
expected an instruction behind }
^ {rex} | ^ {disp32}
expected ptr
mov eax, dword [rax | ^ mov eax, dword | add dword ptr 5, 6 | mov byte ptr, 5 | mov qword
only fs and gs
mov eax, ax:[rbx] | ^ mov eax, dword ptr es:[rbx] | ^ mov eax, ds:[5] | ^ mov eax, cs:[5] | mov xmm1:[rax], eax
behind this colon
^ mov eax, gs:5 | mov gs:eax, ebx | ^ mov eax, dword ptr fs:L | mov fs:, eax
at most three operands
mov eax, ebx, ecx, edx | nop 1, 2, 3, 4 | .rept 1 ~ add 1,1,1,1 ~ .endr
expected an instruction, a directive or a label
, | [rax] | (mov eax, 5) | "text" | + | : | %rax | @ | é nop
too many brackets
''' + '^ .long ' + '(' * 400 + '1' + ')' * 400 + ' | ^ mov eax, ' + '-' * 300 + '5\n'
seen = 0; want = None; taken = []
for l in WRONG.strip('\n').split('\n'):
    if want is None: want = l; continue
    for x in re.split(r'(?<!\\) \| ', l):
        loose = x.startswith('^'); x = x.lstrip('^').strip().replace('\\|', '|'); text = 'L: nop\n.set CONSTANT, 5\n' + x.replace(' ~ ', '\n') + '\nLATER: nop\n'
        o, m = ours(text)
        if o is not None: sys.exit(f'taken, though wrong: {x}')
        if want.lower() not in m.lower(): sys.exit(f'{x}: expected "{want}", got: {m}')
        assert re.match(r"t\.s, line \d+(, in [.\w]+, line \d+)*: \S", m), m
        # Newer versions take a few of them, for example `setne eax` in 2.46
        if not loose and gnu(text)[0] is not None:
            if not OTHER: sys.exit(f'GNU as takes this: {x}')
            taken.append(x)
        seen += 1
    want = None
with open(d + '/r.s', 'w') as f: f.write('.include "r.s"\n')
assert '60 deep' in ours('.include "r.s"\n')[1]
print(f'{seen} wrong lines: each refused with a reason')
if taken: print(f'{version} takes {len(taken)} of them:', *taken, sep=' | '); assert len(taken) < 10

# ---- Damaged lines of the gates. What both take must be the same
base = [l.split('#')[0].strip() for f in ('gate.s', 'linux.s', 'windows.s', 'routines.s') for l in open(S + f) if not re.match(r"\s*(\.(if|else|endif|macro|endm|rept|irp|endr|include|section|intel|set|globl)|api|op |\\|imports|entry |again |called )", l)]
base = [l for l in base if l]; every = [r for r in names_of('REGISTERS').split() if r != '.']
words = sorted({w for l in base for w in re.findall(r'\w+|[^\w\s]', l)} | {'0x80000000', '-1', '255', '256', '128', 'xmm3', 'ah', 'spl', 'word', '*8', 'lock', 'rep', 'cr3', 'ds'})
verbs = sorted({l.split()[0] for l in base if re.match(r'[a-z]\w*( |$)', l)} | {'movsx', 'movsxd', 'cmovne', 'setg', 'lzcnt', 'xadd', 'cmpxchg', 'btc', 'shld', 'imul', 'ror', 'pand', 'cvtsi2sd', 'movd', 'movq', 'bswap', 'xchg', 'lock add'})
names = sorted({w for l in base for w in re.findall(r'[A-Za-z_]\w*', l) if re.search('[A-Z]', w)} - set(every) - {'DWORD', 'PTR', 'WORD', 'BYTE', 'OFFSET', 'A', 'Z'})
head = ''.join(f'.set {w}, {i * 8}\n' if i % 2 else f'{w}: .byte 5\n' for i, w in enumerate(names)) + '1: 2: 3: 4: start: stopped: refuse: mem: nop\n'
def damaged(l):
    for _ in range(R.choice((1, 1, 2, 3))):
        t = re.findall(r'\w+|[^\w\s]|\s+', l)
        if not t: return l
        k = R.randrange(9); i = R.randrange(len(t))
        if k == 0: t[i] = R.choice(words)
        elif k == 1: del t[i]
        elif k == 2: t.insert(i, R.choice(words))
        elif k == 3: t[i] += R.choice('0123456789abdwx[]+-*,"\'')
        elif k == 4 and re.match('[a-z]', t[0]): t[0] = R.choice(verbs)
        else:
            i = R.choice([i for i, x in enumerate(t) if x in every or x[0].isdigit()] or [i])
            t[i] = R.choice(every[16 * (every.index(t[i]) // 16):][:16] if R.random() < .5 and t[i] in every else every if t[i] in every else ['0', '1', '4', '8', '127', '128', '255', '256', '0x7fffffff', '0x80000000', '0xffffffff', '0x100000000', '0xffffffffffffffff', str(R.randrange(1 << 16))])
        l = ''.join(t)
    return l
both = refused = 0
for i in range(10 * ROUNDS):
    l = damaged(R.choice(base)); text = head + l + '\n1: 2: 3: 4: 5: 6: 7: nop\n'; g, e = gnu(text); o, m = ours(text)
    if g is not None and o is not None:
        if g != o: sys.exit(f'{l}: as {g[len(g) - 24:].hex()} here {o[len(o) - 24:].hex()}')
        both += 1
    refused += o is None
print(f'{10 * ROUNDS} damaged lines: {both} taken by both, with the same bytes, {refused} refused')
assert forms >= 440 and checked >= 130000
done(seen, 400, 'wrong lines')
