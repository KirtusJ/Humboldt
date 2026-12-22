/* Runs the heater firmware on this computer: a good rule, damaged ones, and a bad idea. */
#include <stdio.h>
#include <stdlib.h>
#include "heater.c"

static size_t load(const char *p, uint8_t *b, size_t n) { FILE *f = fopen(p, "rb"); if (!f) { perror(p); exit(2); } n = fread(b, 1, n, f); fclose(f); return n; }

int main(int argc, char **argv) {
    uint8_t good[RULE], bad[RULE];
    if (argc != 2) { fprintf(stderr, "usage: test thermostat.hb\n"); return 2; }
    size_t n = load(argv[1], good, sizeof good);
    if (heater_step(150) != 0) { puts("heater on without a rule"); return 1; }
    if (heater_replace(good, n)) { puts("good rule refused"); return 1; }
    if (heater_step(150) != 1 || heater_step(300) != 1) { puts("wrong answer"); return 1; } /* on, then waiting */
    for (int i = 0; i < 4; i++) heater_step(300);
    if (heater_step(300) != 0) { puts("still on when hot"); return 1; }
    long refused = 0, failed_trial = 0, taken = 0;
    for (size_t i = 0; i < n; i++) for (int v = 0; v < 256; v++) {
        if (good[i] == v) continue;
        memcpy(bad, good, n); bad[i] = (uint8_t)v;
        int r = heater_replace(bad, n);
        if (r == 0) { taken++; for (int t = -500; t < 1000; t += 7) heater_step((int16_t)t); } else if (r >= 100) failed_trial++; else refused++;
        if (heater_replace(good, n)) { puts("good rule refused after a bad one"); return 1; }
    }
    printf("%ld changed rules: %ld refused by the check, %ld failed the trial, %ld passed both\n", refused + failed_trial + taken, refused, failed_trial, taken);
    return 0;
}
