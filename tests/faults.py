#!/usr/bin/env python3
"""Do the tests notice faults? Puts one deliberate fault at a time into a copy of the sources, builds it, and runs the tests
that should fail. A fault that no test notices is reported, and this ends with status 1.

usage: tests/faults.py [WORD]                  the faults listed here, or those whose description contains WORD
       tests/faults.py --random COUNT [SEED]   small random changes instead: a number, a comparison, a line left out
It needs cargo. A random change can leave everything as it was, for example in a shortcut. So the
second form lists what no test noticed, for somebody to look at, and always ends with status 0.

Many of the faults are ones this project had: the reviews in acr/04_Reviews.md found them."""
import os, random, re, shutil, signal, subprocess, sys, tempfile, time
if not __debug__: sys.exit('Run Python without -O.')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RANDOM = sys.argv[1:2] == ['--random']; only = '' if RANDOM else sys.argv[1] if len(sys.argv) > 1 else ''
GATE = ['tests/gate.py', './humboldt']; FUZZ = ['target/release/hh', 'fuzz', 'src/x64.hb', '30000', '5']; RECEIVERS = ['target/release/hh', 'receivers', 'src/x64.hb', 'src/eh02.hb', '60000', '5']
WALL = ['tests/wall.py', './humboldt']; WAYS = ['target/release/hh', 'ways', 'src/x64.hb', 'src/eh02.hb', '1500']; TEXT = ['tests/text.py', './humboldt', '400', '3']; UNSIGNED = ['tests/unsigned.py', './humboldt', 'target/release/hh', '2000']; MANY = ['tests/many.py', './humboldt', 'target/release/hh']; FORMS = ['tests/forms.py', 'target/release/hh']; COMMAND = ['tests/command.py', './humboldt']; MESSAGES = ['tests/messages.py', './humboldt', '6000']
CORE = ['cargo', 'test', '--release', '-q', '-p', 'humboldt-core']; SECOND = ['tests/second.py', 'compare', 'target/release/hh', '6000', '5']
faults = [
    # what, file, text, instead, the tests that should notice
    ('steps below zero are not cleared', 'gate.s', '    cmovs r14, rsi\n', '', GATE),
    ('a program gets more steps than its parent has', 'gate.s', '    cmp   rax, r14\n    cmova rax, r14\n', '', GATE),
    ('limits above its own', 'gate.s', '    cmova rax, [rdx + rcx*8 + MEMORY]\n', '', GATE),
    ('powers above its own', 'gate.s', '    test  [rsi + 32], rax\n    jnz   refuse\n', '', GATE),
    ('what an earlier program left can be used', 'gate.s', '    mov   dword ptr [rbp + READY], 0\n', '', GATE),
    ('programs of the archive run as code', 'gate.s', '    test  al, 1                         # a program is not code\n    jnz   refuse\n', '', GATE),
    ('write opens its file before it looks at the bytes', 'gate.s', '    mov   edi, 1                        # both arguments are looked at before a file changes\n    call  bytes\n', '', GATE),
    ('powers cost one step whatever they are handed', 'gate.s', '    add   rsi, rax\n2:  dec   ecx\n    jns   1b\n    call  pay', '2:  dec   ecx\n    jns   1b\n    call  pay', GATE),
    ('the receiver works for nothing', 'gate.s', '    mov   r14, [rbx + STEPS]\n    cmp   byte ptr [rbx + ANSWER], 36', '    cmp   byte ptr [rbx + ANSWER], 36', GATE),
    ('a zero byte hides the end of a name', 'gate.s', '    test  ecx, ecx\n    jnz   refuse\n    pop   rdx', '    pop   rdx', GATE),
    ('the last cell looks for another behind it', 'gate.s', '    cmp   r12, rdx\n    jae   1f\n', '    cmp   r12, rdx\n    ja    1f\n', GATE),
    ('older code stays behind the new', 'gate.s', '    push  rsi\n    movabs rdi, CODE\n    add   rdi, r12\n    mov   esi, CODEMAX + 4096\n', '    push  rsi\n    movabs rdi, CODE\n    mov   esi, CODEMAX + 4096\n', GATE),
    ('a cell remembers how the last program ended', 'gate.s', '    mov   [rbp + ANSWER], rax\n    mov   [rbp + KIND], rax\n    mov   [rbp + HOW], rax\n', '', GATE),
    ('older code can be run again', 'gate.s', '    mov   dword ptr [rbp + SETTLED], 0\n', '', GATE),
    ('vector registers are not cleared', 'gate.s', '    pxor  xmm\\n, xmm\\n\n    .endr\n    xor   eax, eax\n', '    .endr\n    xor   eax, eax\n', GATE),
    ('a program says how much memory it has', 'gate.s', '    cmp   edx, eax\n    ja    full\n    cmp   edi, HEAP', '    cmp   edi, HEAP', GATE),
    ('received code is not asked for', 'gate.s', '    cmp   qword ptr [rbx + ANSWER], 1\n    jne   2f\n', '', GATE),
    ('arguments beyond 4 GiB', 'gate.s', '    lea   rax, [rsi + rcx]\n    shr   rax, 32\n    jnz   refuse\n', '', GATE),
    ('files outside the folder', 'linux.s', '1:  push  10 ', '1:  push  2 ', COMMAND),
    ('code can be written', 'linux.s', '    mov   edx, 5\n', '    mov   edx, 7\n', GATE),
    ('no second wall', 'linux.s', '    mov   edi, 22                       # PR_SET_SECCOMP\n', '    mov   edi, 21\n', GATE),
    ('the wall has a gap for one way to open files', 'linux.s', '    mov   [rsp + BYNAME - FILTER + 12], ecx\n', '', WALL),
    ('the kernel does not know the folders', 'linux.s', '1:  cmp   dword ptr [rbp + 8], 0\n    je    filter\n', '1:  jmp   filter\n', WALL),
    ('memory can be written and run', 'linux.s', '    op 0x54 0 0 6 ', '    op 0x54 0 0 2 ', WALL),
    ('files in the folder for reading can be emptied', 'linux.s', '    or    r12d, 0x4000\n', '', WALL),
    ('code of any size', 'gate.s', '    cmp   ecx, CODEMAX\n    ja    refuse\n    push  rbx\n', '    push  rbx\n', GATE),
    ('commands get what the gate has open', 'linux.s', '    mov   esi, 1\n    mov   eax, 319', '    mov   esi, 2\n    mov   eax, 319', GATE),
    ('commands are not waited for', 'linux.s', '    mov   eax, 61                       # wait4\n', '    mov   eax, 39\n', GATE),
    ('any length without counting', 'eh02.hn', 'const LONGEST = 32000 ', 'const LONGEST = 3200000 ', WAYS),
    ('a jump over a count is measured from the count', 'eh02.hn', 'if get2(ways, w * 2) < way { set2(ways, w * 2, way) }', 'set2(ways, w * 2, 0)', WAYS),
    ('a jump back without a count', 'eh02.hn', 'if marks[t] > 127 { return 0 - 1 } return 0 }', 'return 0 - 1 }', RECEIVERS),
    ('code can write r14', 'eh02.hn', 'const WIDE = 0x3fe5', 'const WIDE = 0x7fe5', RECEIVERS),
    ('a count can add steps', 'eh02.hn', 'if k == 0 or k > 127 or', 'if k == 0 or k > 128 or', WAYS),
    ('addresses below the memory', 'eh02.hn', '    if n == 7 { if c[k + 5] > 127 { return 0 } }\n', '', RECEIVERS),
    ('no check of an index', 'x64.hn', '    rr(g, 0x139, i, 0)\n    stub(g, 3, RANGE)\n}', '    rr(g, 0x139, i, 0)\n}', FUZZ),
    ('products can be too large', 'x64.hn', 'if o < 3 { stub(g, 0, 35) }', 'if o < 2 { stub(g, 0, 35) }', ['matrix']),
    ('no check of a kind', 'x64.hn', 'if mode == 2 { test(g, r, need, m) }', 'if mode == 3 { test(g, r, need, m) }', FUZZ),
    ('the smallest number divided by -1', 'x64.hn', '    p = skip(g, 5)\n    rr(g, 0x189, 2, 0)\n    rr(g, 0x1f7, 2, 3)\n    stub(g, 0, 35)\n    here(g, p)\n', '    p = skip(g, 5)\n    here(g, p)\n', ['matrix']),
    ('a kind is lost across a call', 'x64.hn', 'if m >> k & 0x10000 != 0 { handkind(g, y, k) }', '', FUZZ),
    ('a register nobody set keeps what was there', 'x64.hn', '        m = m >> 1\n', '        m = m << 1\n', FUZZ),
    ('blocks of 257 bytes', 'x64.hn', 'since + 256', 'since + 257', ['blocks']),
    ('plus binds like a comparison of bits', 'make.hn', '+\\x90\\x05-', '+\\x90\\x03-', TEXT),
    ('not less becomes greater', 'make.hn', "if k == '<' { return GE }", "if k == '<' { return '>' }", TEXT),
    ('a register is free before its last use', 'make.hn', 'if i < out { set4(t, k, out) } else { set4(t, k, i) }', 'set4(t, k, i)', TEXT),
    ('a loop counts two', 'make.hn', '    three(s, 0xd0, r << 4 | r, 1)\n    emit(s, 0xc0', '    three(s, 0xd0, r << 4 | r, 2)\n    emit(s, 0xc0', TEXT),
    ('constants are compared the wrong way', 'make.hn', "if k == '>' { return a > b }", "if k == '>' { return a >= b }", COMMAND),
    ('nil shares its register', 'make.hn', '    s[USED] = s[VARS] | s[USED] & 0x8000\n', '    s[USED] = s[VARS]\n', COMMAND),
    ('a missing brace is not noticed', 'make.hn', '    if brackets(s) != 0 { return 0 }\n', '', COMMAND),
    ('after a stop, serve runs the compiler instead of the program', 'humboldt.hn', '        if e != 0 { p[CODE] = c }\n', '', COMMAND),
    ('a name without a value can be used', 'make.hn', '    if n != 0 { if s[HAS] >> n - 1 & 1 == 0 { fail(', '    if n != 0 { if 0 { fail(', TEXT),
    ('a value given before a break counts everywhere behind the loop', 'make.hn', '            if k == BREAK { s[LEFT] = s[LEFT] & s[HAS] }\n', '', COMMAND),
    ('a client raises the limit of steps', 'humboldt.hn', 'if number(t) < n { o[STEPS] = number(t) }', 'o[STEPS] = number(t)', MESSAGES),
    ('numbers with leading zeros', 'humboldt.hn', "if e == at or e > at + 1 and j[at] == '0' { return -1 }", 'if e == at { return -1 }', MESSAGES),
    ('line ends inside a text', 'humboldt.hn', "            if c < ' ' { return -1 }\n", '', MESSAGES),
    ('the server does not say which protocol it speaks', 'humboldt.hn', '        string(r, VERSION)\n        say2(r, "],', '        say2(r, "],', MESSAGES),
    ('a large input is read at once', 'humboldt.hn', 'd = host(3, 0, 65536)', 'd = host(3, 0)', COMMAND),
    ('an answer is shown beside no output', 'humboldt.hn', 'if w or len(out) > 0 {', 'if len(out) > 0 {', COMMAND),
    ('output is not paid for', '../core/src/machine.rs', '        self.work(if v.kind == INT { 0 } else { v.len() })?;\n        let bytes', '        let bytes', CORE),
    ('a host says it wrote more than there is', '../core/src/machine.rs', 'if n > free || round', 'if round', CORE),
    ('what a function between keeps is not in order', '../core/src/machine.rs', '                    from = f.base;\n', '', SECOND),
    ('a place just behind the end', '../core/src/machine.rs', 'i as u64 + w as u64 <= n as u64', 'i as u64 + w as u64 <= n as u64 + 1', SECOND),
    ('a product without a sign has one', 'x64.hn', 'rr(g, 0x1f7, e, 4)', 'rr(g, 0x1f7, e, 5)', UNSIGNED),
    ('less without a sign is less with one', 'x64.hn', 'flag(g, 2, d)', 'flag(g, 12, d)', UNSIGNED),
    ('a sum in place of its second number', 'x64.hn', '        if d == e { e = y; y = d }\n        if d != y { rr(g, 0x189, d, y) }\n        if b == 0xa9', '        if d != y { rr(g, 0x189, d, y) }\n        if b == 0xa9', UNSIGNED),
    ('a carry is lost', '../core/src/machine.rs', ' + (one >> 32) + (two >> 32)', ' + (one >> 32)', CORE),
    ('the receiver takes a product with a sign', 'eh02.hn', 'if g < 2 or g == 5 { return 0 }', 'if g < 2 { return 0 }', FORMS),
    ('the receiver takes a product with the steps left', 'eh02.hn', 'if g > 3 { d = FREE }', 'if g > 3 { d = 0x7fff }', FORMS),
    ('output stays in front of a message', 'x64.hn', '    if a > 15 { li(g, 0, 0x60000000); mem(g, 0x189, 0, OUTPUT) }\n', '', COMMAND),
    ('a message ends nothing', 'x64.hn', '    if b == 0x88 { li(g, 0, at << 8 | 42); emit(g, 0xe9, 5); exit(g) }\n', '', FUZZ),
    ('a message is as long as it likes', 'humboldt.hn', 'd = clip(host(6, OUTPUT), SHOWN)', 'd = host(6, OUTPUT)', COMMAND),
    ('private names are known everywhere', 'make.hn', "    if t[a] == '_' { own = since(s, a) }\n", '', COMMAND),
    ('a name without a value can be used if a function has it', 'make.hn', '            if (t[k * 24 + WHAT] == 0 or t[k * 24 + WHAT] == 4) and look', '            if t[k * 24 + WHAT] == 0 and look', COMMAND),
    ('a call hides a name without a value', 'make.hn', " and look(s, i + 1) != '(' { behind", ' { behind', COMMAND),
    ('two files define one name', 'make.hn', 'given(s, y) == 0 {\n        before', 'given(s, y) == 0 and a < s[LIB] {\n        before', COMMAND),
    ('a constant wins against a parameter', 'make.hn', '        if free(s, peek(s) - 256) == 0 { return 0 }\n', '', COMMAND),
    ('a large number of a function is cut', 'x64.hn', 'return (f[at + 1] & 15) << 8 | f[at + 2]', 'return f[at + 2]', MANY),
    ('one function too many can be called', '../core/src/check.rs', 'wide(file, at).1 >= functions', 'wide(file, at).1 > functions', MANY),
    ('a comment looks like the start of a library', 'humboldt.hn', 'data NAMED = "#\\0library "', 'data NAMED = "# library "', COMMAND),
    ('a library covers a built-in function', 'make.hn', 'if a < s[LIB] or a >= s[OWN] { return fail', 'if a < s[LIB] { return fail', COMMAND),
    ('a text without main runs its first function', 'make.hn', '    if s[ERR] == 0 { begins(s) }\n', '', COMMAND),
    ('two comparisons in a row are two statements', 'make.hn', "    if k > 0 and k < 5 or k == '<' or k == '>' { fail(s, \"comp", "    if 0 { fail(s, \"comp", COMMAND),
    ('the lines do not say where a brace is missing', 'make.hn', '                if k != 0 { p = k }\n', '', COMMAND),
    ('a text in quotes ends in another file', 'make.hn', '        if at < s[LIB] { n = s[LIB] - 1 }\n', '', COMMAND),
    ('the compiler reads behind the end of a library', 'make.hn', '            if k == END { return o[0 : n] }\n', '', COMMAND),
    ('a library cannot define join', 'make.hn', 'WHAT) != 0 and given(s, y) == 0 {', 'WHAT) != 0 {', COMMAND),
    ('a text cannot define join', 'make.hn', '    if y >= JOIN and y < KNOWN and ours(s, p) != 0 { if part(s, y, WHAT) != 0 { over(s); return 0 } }\n', '', COMMAND),
    ('words of other languages get no answer', 'make.hn', '        if OTHERS[at : e] == d { found = 1 }\n', '', COMMAND),
    ('signs of other languages get no answer', 'make.hn', '    else if look(s, p) < 255 { w = sign(s, p, a) }\n', '', COMMAND),
    ('join puts all in one place', 'make.hn', 'paste(o, n, l[i]) n += len(l[i])', 'paste(o, 0, l[i]) n += len(l[i])', COMMAND),
    ('signed has no sign', 'make.hn', 'return sar(x << 64 - n, 64 - n)', 'return (x << 64 - n) >> 64 - n', TEXT),
    ('serve keeps an answer for itself', 'humboldt.hn', '    if p[SHOWS] and len(d) == 0 and kind(a) == 1 { d = join(decimal(a), "\\n", "") }\n', '', COMMAND),
    ('an input too many is ignored', 'humboldt.hn', '        if n > k { return', '        if n > 4 { return', COMMAND),
    ('comments count as inputs of main', 'humboldt.hn', "        else if c == '#' { e = find(t, '\\n', at) }\n", '', COMMAND),
    ('nobody says which input is missing', 'humboldt.hn', 'if (w == 32 or w == 39) and p[GIVEN]', 'if w == 0 and p[GIVEN]', COMMAND),
    ('a missing folder is a mistake of the program', 'humboldt.hn', '    if e == REFUSED { return 2 }\n', '', COMMAND),
    ('a mistake in a text is a missing file', 'humboldt.hn', '    say("\\n")\n    return 1\n}\n# The next cell', '    say("\\n")\n    return 2\n}\n# The next cell', COMMAND),
    ('a stop in decimal is told of another line', 'humboldt.hn', '    if l <= lines(p[TEXT]) + lines(p[MORE]) { return "" }\n', '    if l >= 0 { return "" }\n', COMMAND),
    ('make does not see --output', 'humboldt.hn', '    if kind(o[INTO]) == 2 { name = o[INTO] }\n', '', COMMAND),
    ('a word too many is ignored', 'humboldt.hn', '    if o[COUNT] > most { return', '    if 0 { return', COMMAND),
    ('a refused program does not say what it needs', 'humboldt.hn', '    if w == 9 { s = wants(p) }\n', '', COMMAND),
    ('a wrong kind is not explained', 'humboldt.hn', 'if count(t[at : e], b) { return', 'if 0 { return', COMMAND),
    ('a client hears nothing of an input too many', 'humboldt.hn', 'if len(x) > 0 and takes(origin(p)) == 0 {', 'if 0 {', MESSAGES),
    ('any program writes files that can be run', 'gate.s', '    jne   3f\n    call  own\n', '    jne   3f\n', GATE),
    ('any program says which files can be run', 'gate.s', 'childmark:\n    call  own\n', 'childmark:\n', GATE),
    ('a pipe becomes a command', 'linux.s', '    cmp   eax, 0x8000                   # an ordinary file\n    jne   1f\n', '', COMMAND),
    ('a command keeps the rights of its owner', 'linux.s', '    and   eax, 0x1ff                    # it runs as whoever starts it\n', '', COMMAND),
]
HH = 'target/release/hh'
def tests_of(f):
    """For a random change: every test that has to do with the file."""
    x64 = [[HH, 'edge', 'src/x64.hb'], FUZZ, [HH, 'matrix', 'src/x64.hb', 'dump.hb', '7', '40'], TEXT, [HH, 'blocks', 'src/x64.hb', '300']]
    return {'gate.s': [GATE, WALL, COMMAND, MESSAGES], 'linux.s': [GATE, WALL, COMMAND, MESSAGES], 'eh02.hn': [RECEIVERS, WAYS, ['tests/forms.py', HH]], 'x64.hn': x64,
        'make.hn': [['build'], COMMAND, TEXT, MESSAGES], 'humboldt.hn': [COMMAND, MESSAGES, GATE, ['tests/mcp_client.py', './humboldt']], '../core/src/machine.rs': [CORE, FUZZ, SECOND, [HH, 'matrix', 'src/x64.hb', 'dump.hb', '7', '40']], '../core/src/check.rs': [CORE, FUZZ, SECOND, [HH, 'edge', 'src/x64.hb']]}[f]
def change(R, f, s):
    """One small change to a random line of the text s of file f: what it is, and the new text."""
    lines = s.split('\n'); asm = f.endswith('.s'); swap = {'<': '<=', '<=': '<', '>': '>=', '>=': '>', '==': '!=', '!=': '==', '+': '-', '-': '+', 'and': 'or', 'or': 'and', '&&': '||', '||': '&&', '&': '|', '|': '&', '<<': '>>', '>>': '<<'}
    jumps = {'je': 'jne', 'jne': 'je', 'jz': 'jnz', 'jnz': 'jz', 'ja': 'jae', 'jae': 'ja', 'jb': 'jbe', 'jbe': 'jb', 'js': 'jns', 'jns': 'js', 'cmova': 'cmovb', 'cmovs': 'cmovns'}
    end = lines.index('#[cfg(test)]') if '#[cfg(test)]' in lines else len(lines)
    while True:
        i = R.randrange(1, end); l = lines[i]; code = l.split('//')[0] if f.endswith('.rs') else re.split(r'#(?=\s)', l)[0]
        if not code.startswith('    ') or not code.strip() or 'assert' in code or code.lstrip().startswith(('.', 'data ', '///')): continue
        kind = R.randrange(3); new = None
        if kind == 0 and (asm or re.fullmatch(r'\s+[\w.\[\]() *+]+ [-+|&]?= [^{}]*|\s+[\w.]+\([^{}]*\)[?;]*', code.rstrip())) and not re.match(r'\s*(let|ret|\w+:)\b', code): new = ''
        if kind == 1:
            m = [m for m in re.finditer(r'(?<![\w\'"\\.])\d+(?!\w)|(?<=\W)0x[0-9a-f]+', code)]
            if m: m = R.choice(m); v = int(m[0], 0) + R.choice([1, -1]); new = code[:m.start()] + (hex(v) if m[0].startswith('0x') and v >= 0 else str(max(v, 0))) + code[m.end():]
        if kind == 2:
            m = [m for m in re.finditer(r'\w+' if asm else r'(?<= )(<<|>>|<=|>=|==|!=|&&|\|\||[-<>+&|]|and|or)(?= )', code) if m[0] in (jumps if asm else swap)]
            if m: m = R.choice(m); new = code[:m.start()] + (jumps if asm else swap)[m[0]] + code[m.end():]
        if new is None or new == code: continue
        lines[i] = new; return f'{f}:{i + 1}  {code.strip()}  ->  {new.strip() or "nothing"}', '\n'.join(lines)

missed = []; done = 0
signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))          # so that nothing started here stays
with tempfile.TemporaryDirectory() as d:
    shutil.copytree(ROOT, d + '/h', ignore=shutil.ignore_patterns('target', 'os', '.git', '__pycache__')); os.chdir(d + '/h'); env = dict(os.environ, CARGO_TARGET_DIR=d + '/h/target', PYTHONDONTWRITEBYTECODE='1', HUMBOLDT_TEST_SECONDS='20')
    def sh(*a):
        with subprocess.Popen([sys.executable, *a] if a[0].endswith('.py') else a, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors='replace', env=env, start_new_session=True) as p:
            try: o, e = p.communicate(timeout=120 if RANDOM else 600)
            except BaseException: os.killpg(p.pid, signal.SIGKILL); raise
            return subprocess.CompletedProcess(a, p.returncode, o, e)
    def built(*a): r = sh(*a); assert r.returncode == 0, (a, r.stdout[-500:], r.stderr[-1500:]); return r
    built('cargo', 'build', '--release'); good = d + '/humboldt'; shutil.copy('humboldt', good)
    built(good, 'make', 'tests/host/dump.txt', 'dump.hb')
    def lenient():
        """The build compares the programs with their texts. That notices every fault of the compiler before a test can, so here it does not."""
        b = open('src/build.hn').read(); k = "if o[0 : least(len(o), len(q))] != q {"; assert b.count(k) == 1; open('lenient.txt', 'w').write(b.split('\n', 1)[1].replace(k, 'if 0 {')); built(good, 'make', 'lenient.txt')
    def make(f):
        """Everything that comes from the file f, with the fault in it."""
        if f.endswith('.rs'): built('cargo', 'build', '--release'); return
        if f.endswith('.s'): built(good, 'run', 'src/build.hb', '=', '=build.hn', '--read', 'src', '--allow', 'programs', '--output', 'src/build.hn'); built(good, 'make', 'src/build.hn'); lenient()
        else: built(good, 'make', 'src/' + f)
        r = sh(good, 'run', 'lenient.hb', '--read', 'src', '--allow', 'programs', '--output', 'new')
        if r.returncode: return 'the build'          # the receiver refuses what the changed translator makes, or something stops
        os.chmod('new', 0o755); os.replace('new', 'humboldt')
    def notices(t):
        try: return sh(good, 'run', 'src/build.hb', '--read', 'src', '--allow', 'programs', '--output', 'new').returncode if t == ['build'] else sh(*t).returncode
        except subprocess.TimeoutExpired: assert RANDOM or 'steps' in what, (what, t); return 1          # a fault can make something endless
    lenient(); files = ['gate.s', 'linux.s', 'eh02.hn', 'x64.hn', 'make.hn', 'humboldt.hn', '../core/src/machine.rs', '../core/src/check.rs']
    if RANDOM: R = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 1); faults = [(None, files[i % len(files)], None, None, None) for i in range(int(sys.argv[2]))]
    for what, f, old, new, test in faults:
        if only and only not in what: continue
        p = os.path.normpath('src/' + f); s = open(p).read(); start = time.time()
        kept = {q: open(q, 'rb').read() for q in [p, 'humboldt', 'lenient.hb', 'lenient.hn'] + [f'src/{n}.{e}' for n in ('eh02', 'humboldt', 'x64', 'make', 'build') for e in ('hb', 'hn')]}
        if RANDOM: what, s = change(R, f, s); tests = tests_of(f)
        else: assert s.count(old) == 1, (what, s.count(old)); s = s.replace(old, new); tests = {'matrix': [[HH, 'matrix', 'src/x64.hb', 'dump.hb']], 'blocks': [[HH, 'edge', 'src/x64.hb']]}.get(test[0], [test])
        open(p, 'w').write(s); by = ''
        try: by = make(f) or ''
        except (AssertionError, subprocess.TimeoutExpired):
            if not RANDOM: raise
            by = 'nothing, it cannot be made'
        # Some faults in the translator are noticed sooner: the command cannot be built with them.
        for t in tests:
            if by: break
            if notices(t): by = ' '.join(t[:2] if t[0] in (HH, 'cargo') else t[:1]).replace('target/release/', '')
        if 'cannot' not in by: done += 1
        print(f'{"noticed by " + by if by else "MISSED":32} {what}  ({time.time() - start:.0f} s)', flush=True)
        if not by: missed.append(what)
        for q, b in kept.items(): open(q, 'wb').write(b)
        if f.endswith('.rs'): built('cargo', 'build', '--release')
print(f'{done - len(missed)} of {done} faults noticed'); sys.exit(not RANDOM and (len(missed) > 0 or done == 0))
