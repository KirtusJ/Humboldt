#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static uint8_t *b; static size_t n;
static long fib(long k) { return k < 2 ? k : fib(k - 1) + fib(k - 2); }
static void sort(int64_t *a, long l, long h) {
    while (l < h) {
        int64_t p = a[(l + h) / 2]; long i = l, j = h;
        while (i <= j) { while (a[i] < p) i++; while (a[j] > p) j--; if (i <= j) { int64_t t = a[i]; a[i] = a[j]; a[j] = t; i++; j--; } }
        if (j - l < h - i) { sort(a, l, j); l = i; } else { sort(a, i, h); h = j; }
    }
}
int main(int c, char **v) {
    if (c > 2) { FILE *f = fopen(v[2], "rb"); fseek(f, 0, SEEK_END); n = ftell(f); rewind(f); b = malloc(n + 1); n = fread(b, 1, n, f); }
    if (!strcmp(v[1], "words")) { long k = 0; int in = 0; for (size_t i = 0; i < n; i++) { int w = b[i] > 32; k += in < w; in = w; } printf("%ld\n", k); }
    if (!strcmp(v[1], "crc32")) { uint32_t t[256], x = ~0u; for (uint32_t v = 0; v < 256; v++) { uint32_t c = v; for (int k = 0; k < 8; k++) c = c & 1 ? c >> 1 ^ 0xedb88320 : c >> 1; t[v] = c; } for (size_t i = 0; i < n; i++) x = x >> 8 ^ t[(x ^ b[i]) & 255]; printf("%u\n", ~x); }
    if (!strcmp(v[1], "fib")) printf("%ld\n", fib(32));
    if (!strcmp(v[1], "sieve")) { long m = 10000000, k = 0; uint8_t *s = calloc(m + 1, 1); for (long i = 2; i <= m; i++) if (!s[i]) { k++; for (long j = i * i; j <= m; j += i) s[j] = 1; } printf("%ld\n", k); }
    if (!strcmp(v[1], "numbers")) { long m = 1000000; int64_t *a = malloc(m * 8), x = 12345; for (long i = 0; i < m; i++) { x = (x * 1103515245 + 12345) & 0x7fffffff; a[i] = x; } sort(a, 0, m - 1); long h = 0; for (long i = 0; i < m; i++) h = (h * 31 + a[i]) & 0x7fffffff; printf("%ld\n", h); }
    if (!strcmp(v[1], "nothing")) puts("0");
}
