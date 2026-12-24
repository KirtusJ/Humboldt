/* Humboldt for firmware. Link libhumboldt_device.a.
 *
 * A program can change only `keep`, `memory` and what your own callbacks change.
 * It cannot reach any other address, and it stops after `steps`.
 */
#ifndef HUMBOLDT_H
#define HUMBOLDT_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* A value on its way to or from a power. */
typedef struct {
    int64_t number;       /* kind 1 */
    const uint8_t *bytes; /* kind 2, only until the callback returns */
    size_t length;
    uint8_t kind;         /* 0 nil, 1 integer, 2 bytes */
} humboldt_value;

typedef struct {
    /* Take output. Return false to stop the program. May be NULL, which refuses output. */
    bool (*put)(void *me, const uint8_t *bytes, size_t length);
    /* Use power n on up to four values. To answer with bytes write them to `room`, which has `free` bytes,
       and set the kind and length of `answer`. Return false to stop the program. May be NULL. */
    bool (*power)(void *me, uint8_t n, const humboldt_value values[4], uint8_t *room, size_t free, humboldt_value *answer);
    void *me;
    /* One bit for each power you allow. */
    uint8_t powers;
    /* Take a part of the message of a program that is about to stop itself, which ends with why 42. First it gets NULL:
       a message begins, and what `put` took so far does not count. May be NULL, which ignores messages. */
    bool (*message)(void *me, const uint8_t *bytes, size_t length);
} humboldt_host;

typedef struct {
    int64_t answer;      /* valid if has_answer */
    uint32_t steps_left; /* valid if why is 0 */
    uint32_t at;         /* where in the file it was refused or stopped */
    uint8_t why;         /* 0 finished, below 32 refused before running, 42 stopped by itself, otherwise stopped */
    bool has_answer;
} humboldt_result;

/* Check a program, then run it. `memory` holds the map of the program and its objects.
 * `keep` must be as long as the program's byte 5 says, and changes only if it finishes.
 * With `steps` 0 the program is checked but never started. */
humboldt_result humboldt_run(const uint8_t *file, size_t file_length,
                             const uint8_t *input, size_t input_length,
                             uint8_t *keep, size_t keep_length,
                             uint8_t *memory, size_t memory_length,
                             uint32_t steps, const humboldt_host *host);
#endif
