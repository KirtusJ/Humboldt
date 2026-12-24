#!/usr/bin/env python3
"""The second wall: what the kernel lets the humboldt command do while it runs a program, in case the gate has a hole.

usage: tests/wall.py HUMBOLDT        Linux only

A hole cannot be ordered. So this stops the running process as a debugger does, makes it ask the kernel for something the
gate never asks for, and looks at what happens. "ended" means that the kernel ended the process at once."""
import ctypes, faulthandler, resource, signal, struct, time
from common import *
if sys.platform != 'linux': sys.exit('This test needs Linux.')
C = ctypes.CDLL(None, use_errno=True); C.ptrace.argtypes = [ctypes.c_long, ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p]; C.ptrace.restype = ctypes.c_long
LANDLOCK = C.syscall(444, None, 0, 1)          # its version, or -1
ATTACH, STEP, GET, SET = 16, 9, 12, 13; n = 0
def order(what, pid, data=None):
    if C.ptrace(what, pid, None, data) < 0: raise OSError(ctypes.get_errno(), 'ptrace')
def ask(options, call, *args, kind='serve'):
    """Starts `humboldt serve` with these options, lets it run a program, and then puts the call into its mouth. Text among the
    arguments is placed in its memory. Gives the answer of the kernel, or 'ended'."""
    global n; n += 1; faulthandler.dump_traceback_later(20, exit=True); print(end='.', flush=True)
    p = subprocess.Popen([*H, kind, d + ('/echo.hb' if kind == 'serve' else '/busy.hb'), *options], stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=d)
    try:
        if kind == 'serve': p.stdin.write(b'x\n'); p.stdin.flush(); assert p.stdout.readline() == b'x\n'
        while 'Seccomp:\t2' not in open(f'/proc/{p.pid}/status').read(): time.sleep(.001)
        # The line is written, and the server is on its way to the next one. It is there when it sleeps in `read` (call 0).
        while kind == 'serve' and not (open(f'/proc/{p.pid}/stat').read().rsplit(')', 1)[1].split()[0] == 'S' and open(f'/proc/{p.pid}/syscall').read().split()[0] == '0'): time.sleep(.001)
        assert resource.prlimit(p.pid, resource.RLIMIT_CORE)[0] < 2             # no copy of its memory
        order(ATTACH, p.pid); os.waitpid(p.pid, 0)
        r = (ctypes.c_ulonglong * 27)(); order(GET, p.pid, r); at = r[19] - 0x4000; values = []
        with open(f'/proc/{p.pid}/mem', 'r+b', buffering=0) as m:
            if kind == 'serve': m.seek(r[16] - 2); assert m.read(2) == b'\x0f\x05', 'it does not wait in a call of the kernel'
            else:
                # It is busy in its cell, so the gate's own call of the kernel is used.
                time.sleep(.01); gate = next(int(l.split('-')[0], 16) for l in open(f'/proc/{p.pid}/maps') if ' r-xp ' in l and l.rstrip().endswith('/humboldt')); m.seek(gate); r[16] = gate + m.read(6000).index(b'\x0f\x05\xc3') + 2
            for a in args:
                if isinstance(a, bytes): m.seek(at); m.write(a); values.append(at); at += len(a) + 15 & -16
                else: values.append(a % 2**64)
        values += [0] * 6; r[14], r[13], r[12], r[7], r[9], r[8] = values[:6]; r[10] = call; r[15] = 2**64 - 1; r[16] -= 2
        order(SET, p.pid, r); order(STEP, p.pid); _, status = os.waitpid(p.pid, 0)
        if os.WIFSIGNALED(status): p.returncode = -os.WTERMSIG(status); assert p.returncode == -signal.SIGSYS, status; return 'ended'
        if os.WSTOPSIG(status) == signal.SIGSYS: return 'ended'
        assert os.WSTOPSIG(status) == signal.SIGTRAP, status; order(GET, p.pid, r); return ctypes.c_longlong(r[10]).value
    finally:
        if p.returncode is None: p.kill(); p.wait()
        p.stdin.close(); p.stdout.close()
OPENAT, OPENAT2, CWD = 257, 437, -100; READ, WRITE, EMPTY, NEW = 0, 1, 0o1000, 0o101
def how(flags): return struct.pack('<QQQ', flags, 0o600 if flags & 0o100 else 0, 0)
resource.setrlimit(resource.RLIMIT_CORE, (resource.getrlimit(resource.RLIMIT_CORE)[1],) * 2)
with tempfile.TemporaryDirectory() as d:
    d = os.path.realpath(d); b = d.encode(); os.mkdir(d + '/in'); os.mkdir(d + '/to'); open(d + '/echo.txt', 'w').write('fn main(a) { put(a, "\\n") }'); run('make', d + '/echo.txt')
    def fill():
        for f in ('in/a', 'to/a', 'out'): open(f'{d}/{f}', 'w').write('content')
    open(d + '/busy.txt', 'w').write('fn main() { loop { } }'); run('make', d + '/busy.txt')
    fill(); inside, target, outside = b + b'/in/a\0', b + b'/to/a\0', b + b'/out\0'
    none, folders, keep = [], ['--read', d + '/in', '--write', d + '/to'], ['--keep', d + '/state']
    for options in none, folders, keep:
        assert ask(options, 228, 1, bytes(16)) == 0                          # the clock, which the gate uses
        assert ask(options, 9, 0, 4096, 7, 0x22, -1, 0) == ask(options, 10, 0, 4096, 6) == 'ended' and ask(options, 9, 0, 4096, 3, 0x22, -1, 0) > 0       # memory to write and to run at once, or to write
        for call in (39, 41, 56, 57, 59, 62, 87, 90, 91, 101, 165, 268, 321, 452):  # getpid, socket, clone, fork, execve, kill, unlink, chmod, fchmod, ptrace, mount, fchmodat, bpf, fchmodat2
            assert ask(options, call, 0, 0, 0) == 'ended', (options, call)
    for file in inside, outside:
        assert ask(none, OPENAT, CWD, file, READ, 0) == ask(none, OPENAT2, CWD, file, how(READ), 24) == 'ended'
    # The command makes its output a command. No program can use that, not even then, for that file or another.
    marked = ['--output', d + '/out', '--executable', '--steps', '100000000000']
    assert ask(marked, 228, 1, bytes(16), kind='run') == 0 and os.stat(d + '/out').st_mode & 0o777 == 0o755
    for call, args in ((90, (outside, 0o777)), (91, (1, 0o777)), (268, (CWD, outside, 0o777, 0)), (5, (1, bytes(144)))): assert ask(marked, call, *args, kind='run') == 'ended', call
    os.chmod(d + '/out', 0o644)
    denied = -13
    assert ask(keep, OPENAT, CWD, outside, WRITE, 0) > 2                       # beside its state it may
    if LANDLOCK > 0: assert ask(keep, OPENAT, CWD, b'/etc/passwd\0', READ, 0) == ask(keep, OPENAT2, CWD, b'/etc/passwd\0', how(READ), 24) == denied
    for call in OPENAT, OPENAT2:
        def go(file, flags):
            r = ask(folders, call, CWD, file, *((flags, 0o600) if call == OPENAT else (how(flags), 24))); fine = all(open(f'{d}/{f}').read() == 'content' for f in ('in/a', 'out')); fill(); return r if fine else 'changed'
        assert go(inside, READ) > 2 and go(target, WRITE) > 2 and go(target, WRITE | EMPTY) > 2 and go(b + b'/to/%d\0' % call, WRITE | NEW) > 2
        if LANDLOCK > 0:
            assert [go(f, READ) for f in (outside, target, b'/etc/passwd\0', b'/proc/self/mem\0')] == [denied] * 4
            assert [go(f, WRITE) for f in (outside, inside)] == [denied] * 2 and go(b + b'/in/new\0', WRITE | NEW) == go(b + b'/new\0', WRITE | NEW) == denied
            if LANDLOCK >= 3: assert go(inside, READ | EMPTY) == go(outside, READ | EMPTY) == denied
        assert not os.path.exists(d + '/new') and not os.path.exists(d + '/in/new')
    assert not [f for f in os.listdir(d) if 'core' in f], os.listdir(d)
print(f'Landlock version {LANDLOCK}' if LANDLOCK > 0 else 'This kernel has no Landlock. Files outside the folders were not tried.')
done(n, 92 if LANDLOCK >= 3 else 67, 'requests answered by the kernel as they should be')
