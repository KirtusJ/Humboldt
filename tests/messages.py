#!/usr/bin/env python3
"""The tool server `humboldt mcp` against damaged and hostile messages.

usage: tests/messages.py HUMBOLDT [COUNT] [SEED]

Each message is damaged at random. Python's json module decides what it still is: no JSON, a request, a notification, or
something else. The server has to answer accordingly, with the same id, and has to answer the next message too."""
import json, random, subprocess, sys
from common import *
N = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
R = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 1)
def refuse(x): raise ValueError(x)
def value(b):
    """What a message is, or an exception. Python also takes NaN and Infinity, which are not JSON."""
    return json.loads(b.decode('utf-8', 'strict'), parse_constant=refuse)
class Server:
    def __init__(s, *a): s.p = subprocess.Popen([*H, 'mcp', *a], stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0); s.n = 0; s.rest = b''
    def line(s):
        while b'\n' not in s.rest:
            d = s.p.stdout.read(1 << 20); assert d, 'the server ended'; s.rest += d
        l, s.rest = s.rest.split(b'\n', 1); return json.loads(l)
    def ask(s, b):
        """All replies to one line."""
        s.n += 1; mark = f'mark {s.n}'; s.p.stdin.write(b + b'\n' + json.dumps({'jsonrpc': '2.0', 'id': mark, 'method': 'ping'}).encode() + b'\n'); got = []
        while True:
            r = s.line()
            if r.get('id') == mark: assert r['result'] == {}, r; return got
            got.append(r)
    def call(s, tool, **a): r, = s.ask(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': tool, 'arguments': a}}).encode()); return r
    def end(s): s.p.stdin.close(); assert s.p.wait(20) == 0
s = Server(); kinds = {}
seeds = [json.dumps(x, ensure_ascii=e).encode() for e in (True, False) for x in (
    {'jsonrpc': '2.0', 'id': 7, 'method': 'ping'}, {'jsonrpc': '2.0', 'id': 'é\n"\\', 'method': 'ping', 'params': {'a': [1, -2.5e-3, True, None, {'': []}], '🐧': '\u0001'}},
    {'jsonrpc': '2.0', 'method': 'notifications/initialized'}, {'id': 0, 'method': 'tools/call', 'params': {'name': 'run', 'arguments': {'program': 'fn main(a) { return len(a) }', 'input': 'abc', 'steps': 100}}},
    {'method': 'tools/list', 'id': 1e3, 'params': {}}, {'method': 'initialize', 'id': 5, 'params': {'protocolVersion': '2025-06-18'}}, [1, [2, []], {}], 'ping', -0.5, None)]
bits = [b'{', b'}', b'[', b']', b',', b':', b'"', b'\\', b'\\u12', b'\\ud83d', b'\\udc27', b'0', b'-', b'1e5', b'.', b'true', b'nul', b'NaN', b' ', b'\t', b'\r', b'\x00', b'\x1f', b'\xc3', b'\xff', b'\xf0\x9f\x90\xa7', b'"id":', b'"method":"ping"', b'null', b'"id":null,', b'[' * 300, b'/', b"'", b'01', b'+1']
for i in range(N):
    m = bytearray(R.choice(seeds))
    for _ in range(R.choice([0, 1, 1, 2, 3])):
        a = R.randrange(len(m) + 1)
        k = R.randrange(5)
        if k == 0: m[a:a] = R.choice(bits)
        elif k == 1: del m[a:a + R.randrange(1, 6)]
        elif k == 2 and a < len(m): m[a] = R.randrange(256)
        elif k == 3: b = R.randrange(len(m) + 1); m[a:a] = m[b:b + R.randrange(1, 12)]
        elif k == 4: m[a:a + R.randrange(3)] = R.choice(bits)
    m = bytes(m).replace(b'\n', b' '); got = s.ask(m)
    try: v = value(m)
    except (ValueError, RecursionError): want = 'no JSON'
    else:
        # An object can have a name twice, and the server takes the first. Python takes the last, so ask it for all.
        pairs = []; json.loads(m, object_pairs_hook=lambda p: (pairs.append(p), dict(p))[1]); top = pairs[-1] if isinstance(v, dict) else []; first = {}; [first.setdefault(*p) for p in top]
        if not isinstance(v, dict) or not isinstance(first.get('method'), str): want = 'no request'
        elif 'id' not in first: want = 'notification'
        elif type(first['id']) not in (int, float, str): want = 'no request'
        else: want = 'request'
    if want == 'no JSON': ok = len(got) == 1 and got[0]['id'] is None and got[0]['error']['code'] == -32700
    elif want == 'notification': ok = got == []
    elif want == 'no request': ok = len(got) == 1 and got[0]['error']['code'] == -32600
    else: ok = len(got) == 1 and got[0]['id'] == json.loads(json.dumps(first['id']).encode('utf-8', 'replace') if isinstance(first['id'], str) else json.dumps(first['id'])) and ('result' in got[0]) != ('error' in got[0])
    # Deeper than 256 brackets is refused, which Python takes.
    if not ok and want != 'no JSON' and m.count(b'[') + m.count(b'{') > 256 and got[0]['error']['code'] == -32700: ok = True
    assert ok, (i, want, m, got); kinds[want] = kinds.get(want, 0) + 1
assert all(kinds.get(k, 0) > N // 100 for k in ('no JSON', 'request', 'notification', 'no request')), kinds
# What the server says about itself, as a client of the newest protocol and one of an older ask for it.
r = s.ask(b'{"jsonrpc":"2.0","id":1,"method":"server/discover"}')[0]['result']; assert r['supportedVersions'] == ['2026-07-28'] and 'tools' in r['capabilities'] and 'one page' in r['instructions'], r
r = s.ask(b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18"}}')[0]['result']; assert r['protocolVersion'] == '2025-06-18' and r['serverInfo']['name'] == 'humboldt' and 'tools' in r['capabilities'], r
# Limits. Who starts the server sets them. A client can ask for less, not for more.
s.end(); s = Server('--steps', '100000'); loop = 'fn main() { n = 0 while n < 300000000 { n += 1 } return n }'; n = N
def text(r, bad): assert r['result']['isError'] is bad, r; return r['result']['content'][0]['text']
for a in ({}, {'steps': 10**15}, {'steps': 100001}, {'steps': 10}): assert 'no steps left' in text(s.call('run', program=loop, **a), True); n += 1
count = 'fn main(a) { n = 0 while n < 5000 { n += 1 } return n }'
assert text(s.call('run', program=count), False) == '5000' and 'no steps left' in text(s.call('run', program=count, steps=4000), True); n += 2
for a in ({'steps': 'x'}, {'steps': -1}, {'steps': 1.5}, {'steps': None}, {'input': 5}, {'input': None}, {'input_hex': ['a']}, {'program': 7}): assert s.call('run', **{'program': count, **a})['error']['code'] == -32602, a; n += 1
# Without an input it is nil, as with the command. Two are one too many.
assert text(s.call('run', program='fn main(a) { return kind(a) }'), False) == '0' and text(s.call('run', program='fn main(a) { return kind(a) }', input=''), False) == '2' and s.call('run', program=count, input='a', input_hex='61')['error']['code'] == -32602; n += 3
# One that main does not take is a mistake, unless it is empty: some clients fill in every field. A missing one is named. Options are nothing a client can give.
assert text(s.call('run', program='fn main() { return 5 }', input='x'), True) == 'main takes no input, and there is one' and text(s.call('run', program='fn main() { return 5 }', input=''), False) == '5' and text(s.call('run', program='fn main(a) { return 5 }', input='x'), False) == '5'; n += 3
assert 'len takes bytes or a list. Input 1 is missing\nline 1: ' in text(s.call('run', program='fn main(a) { return len(a) }'), True) and 'no steps left\nline 1: ' in text(s.call('run', program='fn main() { loop { } }'), True) and 'no memory left\nline 1: ' in text(s.call('run', program='fn main() { return bytes(2000000000) }'), True); n += 3
assert text(s.call('run', program='fn main() { return time() + len(read("a")) }'), True) == 'refused at offset 4: a power that is not allowed: time read. A program that comes in a message gets none\n' and text(s.call('run', program='fn mian() { }'), True) == 'line 1: a program starts at fn main, and there is none, at mian\n'; n += 2
# Input that is not hexadecimal, and a line of text that is longer than the notes can count.
assert s.call('run', program=count, input_hex='12 zz')['error']['code'] == -32602; assert 'too long' in text(s.call('run', program='fn main() { return 1 / 0 } #' + 'x' * 65571), True); n += 2
# Large results are cut at the end of a character, and the server goes on.
s.end(); s = Server(); r = text(s.call('run', program='fn main() { b = bytes(190000000) for i in 0 .. 1000 { b[i] = 65 } return b }'), False); assert r.startswith('A' * 1000 + '\0') and r.endswith('\n[190000000 bytes in all. A result shows the first million]') and len(r) < 1100000; n += 1
r = text(s.call('run', program='fn main() { b = bytes(1500000) i = 0 while i < len(b) { b[i] = 0xc3 b[i + 1] = 0xa9 i += 2 } return b[1 : len(b)] }'), False); assert r.startswith('in hexadecimal: a9'); n += 1
r = text(s.call('run', program='fn main() { b = bytes(1500000) i = 0 while i < len(b) { b[i] = 0xe2 b[i + 1] = 0x82 b[i + 2] = 0xac i += 3 } return b }'), False); assert r.startswith('€' * 333333 + '\n['); n += 1
# A message longer than the server takes is one mistake, whatever it contains, and the next one is read well.
for size in (16 << 20, (16 << 20) + 5, 40000000):
    got = s.ask(b'{"jsonrpc":"2.0","id":3,"method":"ping","params":"' + b' {"id":4,"method":"ping"} ' * (size // 26) + b'"}'); assert len(got) == 1 and got[0]['id'] is None and got[0]['error']['code'] == -32700, got; n += 1
got = s.ask(b'{"jsonrpc":"2.0","id":3,"method":"ping","params":"' + b'x' * 16000000 + b'"}'); assert got == [{'jsonrpc': '2.0', 'id': 3, 'result': {}}]; n += 1
s.end(); print(kinds); done(n, N + 20, 'messages answered as they should be')
