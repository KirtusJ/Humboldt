#!/usr/bin/env python3
"""A second compiler for Humboldt text, written separately in Python. usage: first.py TEXT PROGRAM

It made the first version of the compiler in src/make.hn, and tests/bootstrap.py still uses it to check that one:
what it makes of make.hn, run on make.hn, has to give make.hb. It makes longer programs and does not know
`for`, `+=`, named state or the library, so make.hn itself does not use them."""
import hashlib, re, struct, sys

TOKEN = re.compile(r'''\s*(?:(?P<c>\#[^\n]*)|(?P<n>0x[0-9a-fA-F]+|\d+)|(?P<q>'(?:\\x[0-9a-fA-F]{2}|\\.|[^'\\])')|(?P<s>"(?:\\x[0-9a-fA-F]{2}|\\.|[^"\\])*")|(?P<w>[A-Za-z_]\w*)|(?P<o><<|>>|<=|>=|==|!=|[-+*/%&|^~<>=(){}\[\],:;]))''')
ESC = {'n': 10, 't': 9, 'r': 13, '0': 0, '\\': 92, '"': 34, "'": 39}
BIN = {'+': 0x90, '-': 0x91, '*': 0x92, '/': 0x93, '%': 0x94, '&': 0x95, '|': 0x96, '^': 0x97, '<<': 0x98, '>>': 0x99}
OPERATORS = set('+ - * / % & | ^ << >> == != < <= > >= ['.split())
LEVEL = [('|',), ('^',), ('&',), ('<<', '>>'), ('+', '-'), ('*', '/', '%')]
F2 = {'sar': 0x9a, 'ror': 0x9b, 'wadd': 0x9c, 'wmul': 0x9d, 'count': 0xa2}
READ = {'get2': 2, 'get4': 4, 'get8': 8, 'get2b': 10, 'get4b': 12}
WRITE = {'set2': 2, 'set4': 4, 'set8': 8, 'set2b': 10, 'set4b': 12}


WORDS = {'if', 'else', 'while', 'loop', 'break', 'continue', 'return', 'put', 'paste', 'fn', 'const', 'data'} | set(WRITE)


class Bad(Exception): pass


def text(s):
    o, i, s = bytearray(), 0, s[1:-1]
    while i < len(s):
        if s[i] == '\\':
            if s[i + 1] == 'x': o.append(int(s[i + 2:i + 4], 16)); i += 4; continue
            o.append(ESC[s[i + 1]]); i += 2; continue
        o += s[i].encode(); i += 1
    return bytes(o)


class Compiler:
    def __init__(self, src):
        src = re.sub(r'(?m)^(data \w+ *= )((?:[0-9a-f]{2} ?)+)(?=$| *#)', lambda m: m[1] + '"' + ''.join('\\x' + b for b in m[2].split()) + '"', src)
        self.t, at, line = [], 0, 1
        while src[at:].strip():
            m = TOKEN.match(src, at)
            if not m: raise Bad(f'line {line + len(re.match(r"\s*", src[at:])[0].split(chr(10))) - 1}: unexpected {src[at:].strip()[:10]!r}')
            line += src.count('\n', at, m.start(m.lastgroup))
            k = m.lastgroup
            if k == 'c': pass
            self.t.append((k, m[k], line)); line += m[k].count('\n'); at = m.end()
        self.t.append(('e', '', line)); self.p = 0; self.notes = {}; self.about = []
        self.const, self.data, self.items, self.keep, self.powers = {}, {}, [], 0, 0
        self.fns, self.code, self.pending = {}, bytearray(), []
        n = 0
        for i, (k, v, l) in enumerate(self.t):
            if k == 'w' and v == 'fn' : self.fns[self.t[i + 1][1]] = n; n += 1

    # tokens
    def peek(self, n=0):
        while self.t[self.p][0] == 'c':
            self.pending.append(self.t[self.p][1][1:].strip()); self.p += 1
        return self.t[self.p + n][1] if self.t[self.p + n][0] not in 'qs' else self.t[self.p + n][1]
    def kind(self): self.peek(); return self.t[self.p][0]
    def next(self): v = self.peek(); self.p += 1; return v
    def is_(self, v):
        if self.peek() == v and self.kind() in 'ow': self.p += 1; return True
        return False
    def need(self, v):
        if not self.is_(v): self.bad(f'expected {v!r}, found {self.peek()!r}')
    def bad(self, m): raise Bad(f'line {self.t[self.p][2]}: {m}')

    # code
    def emit(self, *b):
        if self.pending:
            at = len(self.code)
            self.notes[at] = (self.notes[at] + ' ' if at in self.notes else '') + ' '.join(self.pending); self.pending = []
        self.code += bytes(b); self.closed = ends(b[0])
    def block(self):
        self.blocks += 1
        if self.blocks > 256: self.bad('too many blocks')
        return self.blocks - 1
    def place(self, n):
        self.emit(2, n)
    def jump(self, n):
        if not self.closed: self.emit(3, n)
    def temp(self):
        self.top += 1; self.most = max(self.most, self.top)
        if self.top > 16: self.bad('more than 16 registers')
        return self.top - 1
    def number(self, r, v):
        if -128 <= v < 128: self.emit(0x20 | r, v & 255)
        elif -2**15 <= v < 2**15: self.emit(0x30 | r, *struct.pack('<h', v))
        elif -2**31 <= v < 2**31: self.emit(0x70 | r, *struct.pack('<i', v))
        elif 0 < v < 2**63: # in pieces
            k = 1 if v < 2**32 else 7
            while k < 32 and v & (1 << k + 1) - 1 == 0: k += 1
            self.number(r, v >> k); self.emit(0xd2, r << 4 | r, k)
            if v & (1 << k) - 1: self.emit(0xd0, r << 4 | r, v & (1 << k) - 1)
        else: self.bad('number too large')

    def dest(self, want):
        """Where a result goes. A variable must keep its value while the rest of the expression may still read it."""
        if want is None or want < self.locals and self.kind() == 'o' and self.peek() in OPERATORS: return self.temp()
        return want

    # expressions return ('n', value) or ('r', register)
    def value(self, want=None): return self.reg(self.expr(want), want)
    def reg(self, e, want=None):
        if e[0] == 'r': return e[1]
        r = self.dest(want)
        self.number(r, e[1]); return r
    def into(self, r):
        e = self.expr(r)
        if e[0] == 'n': self.number(r, e[1])
        elif e[1] != r: self.emit(0x80, r << 4 | e[1])
    def expr(self, want=None):
        if self.peek() == 'not' or self.ahead('or') or self.ahead('and'):
            yes, no, end = self.block(), self.block(), self.block()
            m = self.top; self.either(yes, no, yes); self.top = m
            r = self.dest(want)
            self.place(yes); self.emit(0x20 | r, 1); self.emit(3, end); self.place(no); self.emit(0x20 | r, 0); self.place(end)
            return ('r', r)
        a = self.level(0, want)
        for o in ('==', '!=', '<', '<=', '>', '>='):
            if self.kind() == 'o' and self.peek() == o:
                self.next(); m = self.top; x = self.reg(a); y = self.reg(self.level(0)); self.top = m
                r = self.dest(want)
                if o in ('==', '!='): self.emit(0x9f, r << 4 | x, y)
                elif o in ('<', '>='): self.emit(0x9e, r << 4 | x, y)
                else: self.emit(0x9e, r << 4 | y, x)
                if o in ('!=', '<=', '>='): self.emit(0x2f, 1) if False else self.flip(r)
                return ('r', r)
        return a
    def flip(self, r):
        # 1 - r, without a second register: (r ^ 1) by way of addi and andi
        self.emit(0xd0, r << 4 | r, 1); self.emit(0xd1, r << 4 | r, 1)
    def level(self, n, want=None):
        if n == len(LEVEL): return self.unary(want)
        m = self.top; a = self.level(n + 1, want)
        while self.kind() == 'o' and self.peek() in LEVEL[n]:
            o = self.next()
            if a[0] == 'n':
                q = self.top; b = self.level(n + 1)
                if b[0] == 'n':
                    x, y = a[1], b[1]
                    a = ('n', {'+': lambda: x + y, '-': lambda: x - y, '*': lambda: x * y, '/': lambda: abs(x) // abs(y) * (1 if (x < 0) == (y < 0) else -1), '%': lambda: abs(x) % abs(y) * (-1 if x < 0 else 1), '&': lambda: x & y, '|': lambda: x | y, '^': lambda: x ^ y, '<<': lambda: x << y, '>>': lambda: x >> y}[o]()); continue
                x = self.reg(a); y = b[1]
            else:
                x = a[1]; b = self.level(n + 1)
                if b[0] == 'n':
                    v = b[1]; r = None
                    if o in '+-' and -128 <= (v if o == '+' else -v) < 128: c = (0xd0, (v if o == '+' else -v) & 255)
                    elif o == '&' and 0 <= v < 256: c = (0xd1, v)
                    elif o == '<<': c = (0xd2, v)
                    elif o == '>>': c = (0xd3, v)
                    elif o == '*' and 0 <= v < 256: c = (0xd4, v)
                    else: c = None
                    if c:
                        self.top = m; r = self.dest(want)
                        self.emit(c[0], r << 4 | x, c[1]); a = ('r', r); continue
                    y = self.reg(b)
                else: y = b[1]
            self.top = m; r = self.dest(want)
            self.emit(BIN[o], r << 4 | x, y); a = ('r', r)
        return a
    def unary(self, want=None):
        if self.is_('-'):
            a = self.unary()
            if a[0] == 'n': return ('n', -a[1])
            self.bad('write 0 - x')
        a = self.atom(want)
        while self.kind() == 'o' and self.peek() == '[':
            self.next(); x = a[1]; m = self.top
            i = self.expr()
            if i[0] == 'r' or self.peek() == ':' or not 0 <= i[1] < 256: i = self.reg(i)
            if self.is_(':'):
                j = self.value(); self.need(']'); self.top = m if x < self.locals or x >= m else m
                r = x if want is None and x >= self.locals else self.dest(want)
                self.emit(0xa4, r << 4 | x, i << 4 | j)
            else:
                self.need(']'); self.top = m
                r = x if want is None and x >= self.locals else self.dest(want)
                if type(i) is tuple: self.emit(0xa8, r << 4 | x, i[1])
                else: self.emit(0xa0, r << 4 | x, i)
            a = ('r', r)
        return a
    def args(self, n):
        self.need('('); o = []
        for i in range(n):
            if i: self.need(',')
            o.append(self.value())
        self.need(')'); return o
    def atom(self, want=None):
        k, v = self.kind(), self.next()
        out = lambda: self.dest(want)
        if k == 'n': return ('n', int(v, 0))
        if k == 'q': return ('n', text(v)[0])
        if k == 's':
            r = out(); self.emit(0x50 | r, self.item(text(v))); return ('r', r)
        if v == '(':
            a = self.expr(None if want is not None and want < self.locals else want); self.need(')'); return a
        if k != 'w': self.p -= 1; self.bad(f'unexpected {v!r}')
        if v in self.const: return ('n', self.const[v])
        if v in self.data:
            r = out(); self.emit(0x50 | r, self.data[v]); return ('r', r)
        if v == 'nil':
            r = out(); self.emit(0x80, r << 4 | self.none()); return ('r', r)
        if self.peek() != '(' or self.kind() != 'o':
            if v not in self.vars: self.p -= 1; self.bad(f'{v} has no value yet')
            return ('r', self.vars[v])
        m = self.top
        def done(*b):
            nonlocal m
            self.top = m; r = out(); return r
        if v == 'len': a, = self.args(1); r = done(); self.emit(0x81, r << 4 | a)
        elif v == 'bytes': a, = self.args(1); r = done(); self.emit(0x82, r << 4 | a)
        elif v == 'list': a, = self.args(1); r = done(); self.emit(0x83, r << 4 | a)
        elif v == 'kind': a, = self.args(1); r = done(); self.emit(0x84, r << 4 | a)
        elif v in F2: a, b = self.args(2); r = done(); self.emit(F2[v], r << 4 | a, b)
        elif v in READ: a, b = self.args(2); r = done(); self.emit(0xa6, r << 4 | a, b << 4 | READ[v])
        elif v == 'find':
            self.need('('); a = self.value(); self.need(','); b = self.value(); self.need(','); r = self.temp(); self.into(r); self.need(')')
            self.emit(0xa3, r << 4 | a, b); self.top = m; q = out()
            if q != r: self.emit(0x80, q << 4 | r)
            r = q
        elif v in self.fns or v == 'host':
            self.need('('); o = []
            if v == 'host':
                h = self.expr()
                if h[0] != 'n': self.bad('the power must be a constant')
                self.is_(',')
            while not self.is_(')'):
                if o: self.need(',')
                if len(o) == 4: self.bad('at most 4 arguments')
                o.append(self.value())
            n = len(o); r = done(); a, b, c, d = o + [o[0] if o else 0] * (4 - n)
            if v == 'host': self.emit(0xf0, r << 4 | n, h[1], a << 4 | b, c << 4 | d)
            elif n != self.arity[v]: self.bad(f'{v} takes {self.arity[v]} arguments')
            elif n < 3: self.emit(0xb0 | r, self.fns[v], a << 4 | b)
            else: self.emit(0x60 | r, self.fns[v], a << 4 | b, c << 4 | d)
        else: self.p -= 1; self.bad(f'unknown function {v}')
        return ('r', r)
    def none(self):
        # A register that was never set. r15 is kept free in functions that use nil.
        self.nil = True; return 15
    def item(self, b):
        if b not in self.items: self.items.append(b)
        return self.items.index(b)

    # conditions: jump to `no` when false, fall through when true
    def cond(self, yes, no, then):
        """Jump to `no` if false and `yes` if true, whichever is not `then` (the block that follows)."""
        self.either(yes, no, then)
    def either(self, yes, no, then):
        while True:
            s = self.p
            # find whether an `or` follows this conjunction at this depth
            more = self.ahead('or')
            if not more: return self.both(yes, no, then)
            q = self.block(); self.both(yes, q, q); self.place(q); self.need('or')
    def ahead(self, w):
        d, i = 0, self.p
        while True:
            k, v, _ = self.t[i]
            if k in 'ow':
                if v in ('(', '['): d += 1
                elif v in (')', ']'):
                    if d == 0: return False
                    d -= 1
                elif d == 0 and (v in ('{', '}', ',', ':', ';', '=') or v in WORDS): return False
                elif d == 0 and v == w: return True
                elif d == 0 and v == 'or': return False
            if k == 'e': return False
            i += 1
    def both(self, yes, no, then):
        while True:
            if not self.ahead('and'): return self.test(yes, no, then)
            q = self.block(); self.test(q, no, q); self.place(q); self.need('and')
    def test(self, yes, no, then):
        if self.is_('not'): return self.test(no, yes, then)
        if self.kind() == 'o' and self.peek() == '(' and self.group():
            self.need('('); self.either(yes, no, then); self.need(')'); return
        m = self.top; a = self.level(0); o = self.peek() if self.kind() == 'o' else ''
        if o not in ('==', '!=', '<', '<=', '>', '>='):
            x = self.reg(a); self.top = m
            if then == yes: self.emit(0xc4, x << 4, no)
            else: self.emit(0xc5, x << 4, yes)
            if then not in (yes, no): self.emit(3, no)
            return
        self.next(); b = self.level(0)
        if o in ('==', '!=') and a[0] == 'r' and b[0] == 'n' and 0 <= b[1] < 256:
            # Jump if equal to a number, or unless.
            self.top = m
            if then == yes: self.emit((0x40 if o == '==' else 0xe0) | a[1], b[1], no); return
            self.emit((0xe0 if o == '==' else 0x40) | a[1], b[1], yes)
            if then != no: self.emit(3, no)
            return
        x = self.reg(a); y = self.reg(b); self.top = m
        inv = then == yes
        table = {'==': (0xc2, x, y), '!=': (0xc3, x, y), '<': (0xc0, x, y), '>': (0xc0, y, x), '<=': (0xc1, x, y), '>=': (0xc1, y, x)}
        c = table[{'==': '!=', '!=': '==', '<': '>=', '>': '<=', '<=': '>', '>=': '<'}[o] if inv else o]
        self.emit(c[0], c[1] << 4 | c[2], no if inv else yes)
        if then not in (yes, no): self.emit(3, no)
    def group(self):
        """Is this parenthesis around a condition, not around a value?"""
        d, i = 0, self.p
        while True:
            k, v, _ = self.t[i]
            if k in 'ow':
                if v == '(': d += 1
                elif v == ')':
                    d -= 1
                    if d == 0: return found
                elif v in ('and', 'or', 'not', '==', '!=', '<', '<=', '>', '>='): found = True
            if i == self.p: found = False
            i += 1

    # statements
    def body(self, brk=None, cont=None):
        self.need('{')
        while not self.is_('}'):
            self.statement(brk, cont)
        if self.pending: self.pending = []
    def statement(self, brk, cont):
        if self.closed: self.bad('nothing reaches this statement')
        self.top = self.locals
        k, v = self.kind(), self.next()
        if v == ';' : return
        if v == 'if':
            end = None
            while True:
                yes, no = self.block(), self.block(); self.top = self.locals; self.cond(yes, no, yes); self.place(yes); self.body(brk, cont)
                if self.is_('else'):
                    if end is None: end = self.block()
                    self.jump(end); self.place(no)
                    if self.is_('if'): continue
                    self.body(brk, cont)
                    self.place(end) if end in self.used() or not self.closed else None
                else:
                    self.place(no)
                    if end is not None: self.place(end)
                return
        if v == 'while':
            top, yes, no = self.block(), self.block(), self.block(); self.place(top)
            self.cond(yes, no, yes); self.place(yes); self.body(no, top); self.jump(top); self.place(no); return
        if v == 'loop':
            top, no = self.block(), self.block(); self.place(top); self.body(no, top); self.jump(top); self.place(no); return
        if v == 'break': self.emit(3, brk); return
        if v == 'continue': self.emit(3, cont); return
        if v == 'return':
            if self.kind() == 'o' and self.peek() == '}': self.emit(0x86, 0); return
            e = self.expr()
            if e[0] == 'n' and -128 <= e[1] < 128: self.emit(0x86, e[1] & 255)
            else: self.emit(0x10 | self.reg(e))
            return
        if v == 'put': r, = self.args(1); self.emit(0x85, r); return
        if v == 'paste': a, b, c = self.args(3); self.emit(0xa5, a << 4 | b, c); return
        if v in WRITE: a, b, c = self.args(3); self.emit(0xa7, a << 4 | b, c << 4 | WRITE[v]); return
        if k != 'w': self.p -= 1; self.bad(f'unexpected {v!r}')
        if self.kind() == 'o' and self.peek() == '=':
            self.next(); new = v not in self.vars
            if v in self.const or v in self.data: self.bad(f'{v} is a constant')
            if new:
                r = self.locals; self.locals += 1; self.top = self.locals; self.most = max(self.most, self.locals)
                if r > 15: self.bad('more than 16 registers')
                self.into(r); self.vars[v] = r
            else:
                self.into(self.vars[v])
            return
        if self.kind() == 'o' and self.peek() == '[':
            # x[i] = v, x[i][j] = v
            x = self.vars.get(v)
            if x is None: self.p -= 1; self.bad(f'{v} has no value yet')
            while True:
                self.need('['); i = self.value(); self.need(']')
                if self.is_('='): z = self.value(); self.emit(0xa1, x << 4 | i, z); return
                r = self.temp(); self.emit(0xa0, r << 4 | x, i); x = r
        self.p -= 1; self.atom(); self.top = self.locals
    def used(self):
        """Blocks some jump in this function names."""
        o, i = set(), self.start
        while i < len(self.code):
            b = self.code[i]; w = width(b)
            if jumps(b): o.add(self.code[i + w - 1])
            i += w
        return o
    def function(self):
        name = self.next(); self.need('('); self.vars, self.nil = {}, False
        while not self.is_(')'):
            if self.vars: self.need(',')
            self.vars[self.next()] = len(self.vars)
        self.locals = self.top = self.most = len(self.vars); self.blocks = 0
        at = len(self.code); self.emit(1); self.start = at + 1; self.closed = False
        params = list(self.vars)
        self.body()
        if not self.closed:
            self.emit(0x86, 0)
        if self.nil and self.most > 15: raise Bad(f'{name}: a function that uses nil can use 15 registers')
        self.tidy()
        regs = ' '.join(f'r{r} {v}' for v, r in self.vars.items())
        self.notes[at] = f'{name}({", ".join(params)})' + (f'. {self.notes[at]}' if at in self.notes else '') + (f' [{regs}]' if regs else '')
    def tidy(self):
        """Drop blocks nothing jumps to and jumps to the next instruction. Renumber."""
        while True:
            ins, i = [], self.start
            while i < len(self.code): w = width(self.code[i]); ins.append([i, bytes(self.code[i:i + w])]); i += w
            used = set()
            for _, b in ins:
                if jumps(b[0]): used.add(b[-1])
            keep, k = [], 0
            closed = False
            alias = {}
            for j, (i, b) in enumerate(ins):
                if b[0] == 2:
                    if b[1] not in used: continue
                    if keep and keep[-1][1][0] == 2: alias[b[1]] = keep[-1][1][1]; continue
                    closed = False
                elif closed: continue
                elif b[0] == 3:
                    n, hit = j + 1, False
                    while n < len(ins) and ins[n][1][0] == 2: hit |= ins[n][1][1] == b[1]; n += 1
                    if hit: continue
                closed = ends(b[0])
                keep.append([i, b])
            if not keep or not ends(keep[-1][1][0]): raise Bad('a block at the end leads nowhere')
            new = bytearray(); notes = {}
            order = {}
            for i, b in keep:
                if b[0] == 2: order[b[1]] = len(order)
            res = lambda n: order[alias.get(n, n)]
            for i, b in keep:
                if i in self.notes: notes[self.start + len(new)] = self.notes[i]
                if b[0] == 2 or jumps(b[0]): b = b[:-1] + bytes([res(b[-1])])
                new += b
            old = bytes(self.code[self.start:])
            self.notes = {i: v for i, v in self.notes.items() if i < self.start} | notes
            self.code = self.code[:self.start] + new
            if old == bytes(new): return self.number_blocks()
    def number_blocks(self):
        """Until here a block carries its number. In the program its place gives it. A long piece without one gets one."""
        ins, i, size, named, n = [], self.start, 1, {}, 0
        while i < len(self.code):
            b = self.code[i]; w = width(b)
            size = 1 if b == 2 else size + w
            if size > 256: ins.append(b'\2'); n += 1; size = 1 + w
            if b == 2: named[self.code[i + 1]] = n; n += 1
            ins.append(bytes(self.code[i:i + w])); i += w
        if n > 256: raise Bad('too many blocks')
        self.code = self.code[:self.start] + b''.join(b[:1] if b[0] == 2 else b[:-1] + bytes([named[b[-1]]]) if jumps(b[0]) else b for b in ins)

    def compile(self):
        self.arity = {}
        for i, (k, v, l) in enumerate(self.t):
            if k == 'w' and v == 'fn':
                n, j = 0, i + 3
                while self.t[j][1] != ')': n += self.t[j][0] == 'w'; j += 1
                self.arity[self.t[i + 1][1]] = n
        first = True
        while self.kind() != 'e':
            if first and self.pending: self.about = self.pending; self.pending = []
            first = False
            v = self.next()
            if v == 'const':
                n = self.next(); self.need('='); self.top = self.locals = 0; e = self.level(0)
                if e[0] != 'n': self.bad('not a constant')
                self.const[n] = e[1]; self.pending = []
            elif v == 'data':
                n = self.next(); self.need('='); b = bytearray()
                while True:
                    k = self.kind()
                    if k == 's': b += text(self.next())
                    elif k in 'nw' and re.fullmatch(r'[0-9a-f]{2}', self.peek()): b.append(int(self.next(), 16))
                    else: break
                self.data[n] = self.item(bytes(b)); self.pending = []
            elif v == 'keep':
                if self.kind() == 'w': raise Bad('the draft compiler has no named state')
                self.keep = self.level(0)[1]
            elif v == 'powers':
                while self.kind() == 'n': self.powers |= 1 << int(self.next())
            elif v == 'fn': self.function()
            else: self.p -= 1; self.bad(f'unexpected {v!r}')
        head = b'HB03' + bytes([self.powers, self.keep, len(self.items)]) + b''.join(struct.pack('<H', len(d)) + d for d in self.items)
        file = head + bytes(self.code) + b'\xff'
        notes = {0: '\n'.join(self.about)} | {i + len(head): v for i, v in self.notes.items()}
        hn = b'HN01' + hashlib.sha256(file).digest() + b''.join(struct.pack('<HH', i, len(v.encode())) + v.encode() for i, v in sorted(notes.items()) if v)
        return file, hn


def width(b):
    """The length of an instruction. A block has its number here."""
    if b in (1, 255) or 0x10 <= b < 0x20: return 1
    if b in (2, 3) or 0x20 <= b < 0x30 or 0x50 <= b < 0x60 or 0x80 <= b < 0x87: return 2
    if 0x60 <= b < 0x70: return 4
    if 0x70 <= b < 0x80 or b == 0xf0: return 5
    return 3
def jumps(b): return b == 3 or b >> 4 in (4, 14) or 0xc0 <= b < 0xc8
def ends(b): return b == 3 or b >> 4 == 1 or b == 0x86


if __name__ == '__main__':
    sys.setrecursionlimit(10000)
    try: file, notes = Compiler(open(sys.argv[1], encoding='utf-8').read()).compile()
    except Bad as e: sys.exit(f'{sys.argv[1]}: {e}')
    open(sys.argv[2], 'wb').write(file)
    print(f'{sys.argv[2]}: {len(file)} bytes')
