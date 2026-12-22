/* A heater whose rule can be replaced while it runs.
 *
 * The firmware reads the sensor and drives the heater. The rule only sees two
 * bytes of temperature and answers 1 or 0. A replacement is checked and tried
 * on made-up readings before it takes over, so a damaged one never does.
 */
#include "humboldt.h"
#include <string.h>

enum { RULE = 512, WORK = 256, STEPS = 2000 };
static uint8_t rule[RULE], keep[4], work[WORK];
static size_t rule_length;
static const humboldt_host nothing = {0};

static int decide(const uint8_t *file, size_t length, int16_t tenths, uint8_t *state) {
    uint8_t reading[2] = {(uint8_t)tenths, (uint8_t)((uint16_t)tenths >> 8)};
    humboldt_result r = humboldt_run(file, length, reading, 2, state, file[5], work, WORK, STEPS, &nothing);
    return r.why == 0 && r.has_answer && (r.answer == 0 || r.answer == 1) ? r.answer : -1;
}

/* Take a new rule from outside. Returns 0, or says why not. */
int heater_replace(const uint8_t *file, size_t length) {
    static const struct { int16_t tenths; int8_t want; } trial[] = {
        {0, 1}, {400, 0}, {-32768, 0}, {32767, 0}, /* cold, hot, and a broken sensor both ways */
    };
    if (length < 8 || length > RULE || file[5] > sizeof keep) return 1;
    humboldt_result r = humboldt_run(file, length, NULL, 0, NULL, 0, work, WORK, 0, &nothing);
    if (r.why) return r.why;
    for (size_t i = 0; i < sizeof trial / sizeof *trial; i++) {
        uint8_t fresh[sizeof keep] = {0};
        if (decide(file, length, trial[i].tenths, fresh) != trial[i].want) return 100 + (int)i;
    }
    memcpy(rule, file, length);
    rule_length = length;
    memset(keep, 0, sizeof keep);
    return 0;
}

/* Called for every reading. A rule that stops for any reason means off. */
int heater_step(int16_t tenths) {
    return rule_length ? decide(rule, rule_length, tenths, keep) == 1 : 0;
}
