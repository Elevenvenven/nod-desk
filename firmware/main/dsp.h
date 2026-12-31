#pragma once
#include <stdint.h>
#include <stdatomic.h>
#include <stdbool.h>

enum { BLOCK=48, FIFO_LEN=2048, PREFILL=288, PLAY_LIMIT=13760 };
typedef struct {
    int16_t pcm[FIFO_LEN];
    _Atomic uint32_t read, written, dropped, underrun;
    uint32_t phase;
    bool primed;
} stream_t;

typedef struct {
    uint16_t on_ms;
} permission_t;

bool permission_tick(permission_t *p, bool request, uint32_t elapsed_ms);
int32_t level_q15(int16_t db256);
void stream_push(stream_t *s, const int16_t *pcm, unsigned count);
void stream_discard(stream_t *s);
unsigned capture_packet(stream_t *s, int16_t *dst, int32_t gain);
void render_block(stream_t *s, int16_t *dst, int32_t gain);
unsigned stream_depth(stream_t *s);
