#!/usr/bin/env python3
"""Random programs, written as Humboldt text and as Python at the same time. Both have to give the same output.

usage: tests/text.py HUMBOLDT [COUNT] [SEED]

This checks what the compiler means by operators, conditions, loops, calls and the lifetime of variables,
against Python, which knows nothing of Humboldt. Many small programs go into one text to keep it fast."""
import os, random, subprocess, sys, tempfile
from common import *
N, SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 200, sys.argv[3] if len(sys.argv) > 3 else '1'
R = random.Random('text' + SEED)
M = 2**63
class Stop(Exception): pass
def fit(v):
    if not -M <= v < M: raise Stop
    return v
def shl(a, b): v = a << (b & 63) & 2 * M - 1; return v - 2 * M if v >= M else v
def shr(a, b): v = (a & 2 * M - 1) >> (b & 63); return v - 2 * M if v >= M else v
def div(a, b):
    if b == 0: raise Stop
    q = abs(a) // abs(b); return fit(q if (a < 0) == (b < 0) else -q)
def rem(a, b): return a - b * div(a, b)
def ror(a, b): a &= 2**32 - 1; b &= 31; return (a >> b | a << 32 - b) & 2**32 - 1
def signed(v): v %= 2 * M; return v - 2 * M if v >= M else v
def high64(a, b): return signed((a % (2 * M)) * (b % (2 * M)) // (2 * M))
def low(a, b): k = fit(64 - b); return shl(a, k) >> (k & 63)
WHOLE = dict(signed=low, add64=lambda a, b: signed(a + b), mul64=lambda a, b: signed(a * b), high64=high64, below64=lambda a, b: int(a % (2 * M) < b % (2 * M)))
ENV = dict(fit=fit, shl=shl, shr=shr, div=div, rem=rem, ror=ror, Stop=Stop, **WHOLE)
LEVEL = {'|': 1, '^': 2, '&': 3, '<<': 4, '>>': 4, '+': 5, '-': 5, '*': 6, '/': 6, '%': 6}
PY = {'|': '(%s | %s)', '^': '(%s ^ %s)', '&': '(%s & %s)', '<<': 'shl(%s, %s)', '>>': 'shr(%s, %s)', '+': 'fit(%s + %s)', '-': 'fit(%s - %s)', '*': 'fit(%s * %s)', '/': 'div(%s, %s)', '%': 'rem(%s, %s)'}
class Function:
    def __init__(s, name, params, others): s.vars = list(params); s.fixed = []; s.name, s.others, s.loops, s.h, s.p, s.n = name, others, 0, [], [], 0; s.lost = False
    def number(s): return R.choice([0, 1, 2, 3, 7, 8, 31, 63, 127, 128, 255, 256, 1000, 65536, 2**31 - 1, 2**31, 2**32 - 1, 2**40 + 5, R.randrange(100)])
    def value(s, d):
        """Text, how tightly it binds, and Python."""
        k = R.random()
        if d == 0 or k < .3:
            if s.vars and R.random() < .75: v = R.choice(s.vars); return v, 9, v
            n = s.number(); t = hex(n) if R.random() < .3 else str(n); return t, 9, str(n)
        if k < .82:
            o = R.choice(list(LEVEL)); a, x, p = s.value(d - 1); b, y, q = s.value(d - 1); l = LEVEL[o]
            if x < l or R.random() < .1: a = f'({a})'
            if y <= l or R.random() < .1: b = f'({b})'
            return f'{a} {o} {b}', l, PY[o] % (p, q)
        if k < .88: a, x, p = s.value(d - 1); return f'-({a})', 8, f'fit(0 - {p})'
        if k < .90: a, x, p = s.value(d - 1); return f'~({a})', 8, f'(~{p})'
        if k < .93: c, p = s.condition(d - 1); return f'({c})', 9, f'int({p})'
        if s.others and k < .97:
            f, n = R.choice(s.others); a = [s.value(d - 1) for _ in range(n)]
            return f'{f}({", ".join(x[0] for x in a)})', 9, f'{f}({", ".join(x[2] for x in a)})'
        a, b = s.value(d - 1), s.value(d - 1); f = R.choice(['ror', *WHOLE]); return f'{f}({a[0]}, {b[0]})', 9, f'{f}({a[2]}, {b[2]})'
    def condition(s, d):
        k = R.random()
        if d > 0 and k < .4:
            o = R.choice(['and', 'or']); a, p = s.condition(d - 1); b, q = s.condition(d - 1)
            wrap = lambda t: f'({t})' if (o == 'and' and ' or ' in t) or R.random() < .2 else t
            return f'{wrap(a)} {o} {wrap(b)}', f'(({p}) {o} ({q}))'
        if d > 0 and k < .5: a, p = s.condition(d - 1); return f'not ({a})', f'(not ({p}))'
        # Two constants, which the compiler compares itself.
        if k < .55: a = s.number(); b = R.choice([a, a + 1, s.number()]); o = R.choice(['==', '!=', '<', '<=', '>', '>=']); return f'{a} {o} {b}', f'({a} {o} {b})'
        if k < .63: a = s.value(1); return (a[0] if a[1] == 9 else f'{a[0]}') + ' != 0', f'({a[2]} != 0)'
        o = R.choice(['==', '!=', '<', '<=', '>', '>=']); a, b = s.value(min(d, 1)), s.value(min(d, 1)); return f'{a[0]} {o} {b[0]}', f'({a[2]} {o} {b[2]})'
    def line(s, h, p, i): s.h.append('    ' * i + h); s.p.append('    ' * i + p)
    def new(s): s.n += 1; return f'v{s.n}'
    def body(s, i, d, loop):
        before = list(s.vars)
        for _ in range(R.randrange(1, 5)):
            k = R.random(); d2 = R.choice([1, 2, 3])
            if k < .35 or d == 0:
                v = s.new() if len(s.vars) < 9 and R.random() < .5 else R.choice([v for v in s.vars if v not in s.fixed] or [s.new()]); x = s.value(d2); s.line(f'{v} = {x[0]}', f'{v} = {x[2]}', i)
                if v not in s.vars: s.vars.append(v)
            elif k < .45 and set(s.vars) - set(s.fixed): v, o, x = R.choice([v for v in s.vars if v not in s.fixed]), R.choice(list('+-*/%&|^')), s.value(d2); s.line(f'{v} {o}= {x[0]}', f'{v} = {PY[o] % (v, x[2])}', i)
            elif k < .7:
                # Sometimes every branch gives a new variable its value, or leaves. Then it exists behind them. At times one branch forgets it, or a loop does it.
                v = s.new() if loop and len(s.vars) < 8 and R.random() < .5 or len(s.vars) < 8 and R.random() < .3 else None; surely = True; got = False
                def arm():
                    nonlocal surely, got
                    how = R.random() if v else 1
                    if v and loop and how < .15: x = R.choice(['break', 'continue']); s.line(x, x, i + 1); return
                    got = got or how < .98
                    if v and how < .55: x = s.value(1); s.line(f'{v} = {x[0]}', f'{v} = {x[2]}', i + 1)
                    s.body(i + 1, d - 1, loop)
                    if v and .55 <= how < .98: x = s.value(1); s.line(f'{v} = {x[0]}', f'{v} = {x[2]}', i + 1)
                    if v and how >= .98: surely = False
                c, p = s.condition(2); s.line(f'if {c} {{', f'if {p}:', i); arm()
                if R.random() < .3: c, p = s.condition(1); s.line(f'}} else if {c} {{', f'elif {p}:', i); arm()
                if v or R.random() < .5: s.line('} else {', 'else:', i); arm()
                s.h.append('    ' * i + '}')
                if got: s.vars.append(v); s.line(f'put(decimal({v}), " ")', f'out.append({v})', i); s.lost = s.lost or not surely
            elif k < .85 and s.loops < 3:
                s.loops += 1; v = s.new(); n = R.randrange(0, 6); a = R.randrange(0, 3); s.line(f'for {v} in {a} .. {n} {{', f'for {v} in range({a}, {n}):', i); s.vars.append(v)
                s.fixed.append(v); s.body(i + 1, d - 1, True); s.vars.remove(v); s.h.append('    ' * i + '}')
            elif k < .92 and loop: w = R.choice(['break', 'continue']); c, p = s.condition(1); s.line(f'if {c} {{ {w} }}', f'if {p}: {w}', i)
            else: x = s.value(d2); s.line(f'put(decimal({x[0]}), " ")', f'out.append({x[2]})', i)
        s.vars = [v for v in s.vars if v in before]          # one made in a branch may not exist behind it
        s.p.append('    ' * i + 'pass')
def program(k):
    fs, h, p = [], [], []; lost = False
    for j in range(R.randrange(0, 3)):
        n = R.randrange(1, 4); f = Function(f'f{k}x{j}', [f'a{i}' for i in range(n)], list(fs)); f.body(1, 1, False); x = f.value(2); lost = lost or f.lost
        h += [f'fn {f.name}({", ".join(f"a{i}" for i in range(n))}) {{', *f.h, f'    return {x[0]}', '}']
        p += [f'def {f.name}({", ".join(f"a{i}" for i in range(n))}):', *f.p, f'    return {x[2]}']; fs.append((f.name, n))
    f = Function('main', [], fs); f.body(1, 3, False); f.body(1, 2, False); lost = lost or f.lost
    return '\n'.join(['fn main() {', *f.h, '    put("end\\n")', '}', *h]) + '\n', '\n'.join(['def main():', *f.p, *p]) + '\n', lost
ran = stopped = wide = lost = 0
with tempfile.TemporaryDirectory() as d:
    for k in range(N):
        h, p, forgot = program(k); out = []; e = dict(ENV, out=out); exec(p, e)
        try: e['main'](); want = ''.join(f'{v} ' for v in out) + 'end\n'
        except Stop: want = None
        except NameError: want = 'a name without a value'; assert forgot
        open(d + '/p.txt', 'w', newline='', encoding='utf-8').write(h); r = subprocess.run([*H, 'run', d + '/p.txt', '--steps', '20000000'], capture_output=True, text=True)
        if r.returncode == 1 and 'stopped' not in r.stderr and any(w in r.stderr for w in ('too many values', 'constant is too large', 'division by zero')): wide += 1; continue
        # Whoever forgets a value is refused, and nobody else
        if forgot and r.returncode == 1 and 'may have no value' in r.stderr: lost += 1; ran += 1; continue
        ok = r.stdout == want if want is not None else r.returncode == 1 and 'stopped' in r.stderr
        if not ok: open('different.txt', 'w').write(h); sys.exit(f'program {k} differs, see different.txt\nPython   {want}\nHumboldt {r.stdout}{r.stderr}')
        ran += 1; stopped += want is None
assert stopped < ran * 2 // 3
print(f'{stopped} of them stop, because a number does not fit or is divided by zero. {wide} more were refused, because they need too many registers or a constant part fails. {lost} use a name that may have no value, and are refused')
assert lost > ran // 500
done(ran, N * 2 // 5, 'random texts give what Python gives')
