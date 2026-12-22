import sys
what = sys.argv[1]; b = open(sys.argv[2], 'rb').read() if len(sys.argv) > 2 else b''
def fib(k): return k if k < 2 else fib(k - 1) + fib(k - 2)
def sort(a, l, h):
    while l < h:
        p = a[(l + h) // 2]; i = l; j = h
        while i <= j:
            while a[i] < p: i += 1
            while a[j] > p: j -= 1
            if i <= j: a[i], a[j] = a[j], a[i]; i += 1; j -= 1
        if j - l < h - i: sort(a, l, j); l = i
        else: sort(a, i, h); h = j
def words():
    k = 0; inside = False
    for c in b:
        w = c > 32
        if w and not inside: k += 1
        inside = w
    return k
def crc32():
    x = 0xffffffff
    for c in b:
        x ^= c
        for _ in range(8): x = x >> 1 ^ 0xedb88320 if x & 1 else x >> 1
    return x ^ 0xffffffff
def sieve():
    m = 10000000; k = 0; s = bytearray(m + 1)
    for i in range(2, m + 1):
        if not s[i]:
            k += 1
            for j in range(i * i, m + 1, i): s[j] = 1
    return k
def numbers():
    m = 1000000; a = [0] * m; x = 12345
    for i in range(m): x = (x * 1103515245 + 12345) & 0x7fffffff; a[i] = x
    sort(a, 0, m - 1); return int(all(a[i - 1] <= a[i] for i in range(1, m)))
print({'words': words, 'crc32': crc32, 'fib': lambda: fib(32), 'sieve': sieve, 'numbers': numbers}[what]())
