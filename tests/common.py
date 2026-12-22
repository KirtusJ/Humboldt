"""What the tests of the humboldt command share.

The command to test is one argument. It can have several words: "wine humboldt.exe". Every test ends with `done`,
which fails if fewer things were checked than the test is known to have. A test that did nothing does not pass."""
import atexit, os, shlex, subprocess, sys, tempfile
if not __debug__: sys.exit('These tests are made of assertions. Run Python without -O.')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def words(s):
    w = shlex.split(s, posix=os.name != 'nt')
    return [os.path.abspath(x) if os.path.exists(x) else x for x in w]
if len(sys.argv) < 2: sys.exit(sys.modules['__main__'].__doc__)
H = words(sys.argv[1])
WINDOWS = H[-1].lower().endswith('.exe') or os.name == 'nt'
WINE = WINDOWS and os.name != 'nt'
_ended = []
def _unfinished():
    if not _ended: print('NOT FINISHED', file=sys.stderr); sys.stderr.flush(); os._exit(1)
atexit.register(_unfinished)
def done(n, least, what):
    _ended.append(1)
    if n < least: sys.exit(f'only {n} of at least {least} {what}')
    print(n, what)
SECONDS = float(os.environ.get('HUMBOLDT_TEST_SECONDS', 120))
def run(*a, stdin=b'', status=0, cwd=None, seconds=SECONDS):
    """Runs the command and looks at its exit status. Returns what it wrote: bytes, or both outputs as text if it failed."""
    r = subprocess.run([*H, *a], input=stdin, capture_output=True, cwd=cwd, timeout=seconds)
    assert status is None or r.returncode == status, (a, r)
    return r.stdout if status in (0, None) else (r.stdout + r.stderr).decode()
