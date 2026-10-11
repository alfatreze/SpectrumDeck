#ifndef SPECTRUMDECK_CONTROLS_LAUNCH_H
#define SPECTRUMDECK_CONTROLS_LAUNCH_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
/* Immutable caller-owned buffer. No heap, packed pointer casts, or hardware I/O.
 * Structural validation does not confer release/ROM launch qualification. */
typedef struct {
    const uint8_t *bytes;
    uint32_t length;
    uint16_t actions, bindings, steps, text_bytes;
    uint8_t kind; /* 1 SDCP, 2 SDLR; zero on invalid */
} sd_controls_launch;
typedef struct { uint64_t keys; uint16_t frames, first_step, steps; uint8_t behavior, joystick; } sd_control_action;
typedef struct { uint16_t buttons; uint8_t layer, action; } sd_control_binding;
typedef struct { uint64_t keys; uint16_t frames; uint8_t joystick; } sd_control_step;
typedef struct { uint64_t keys; uint32_t timeout_frames; uint16_t argument; uint8_t opcode; } sd_launch_op;
bool sd_controls_launch_open(sd_controls_launch *, const void *, size_t);
bool sd_control_get_action(const sd_controls_launch *, uint16_t, sd_control_action *);
bool sd_control_get_binding(const sd_controls_launch *, uint16_t, sd_control_binding *);
bool sd_control_get_step(const sd_controls_launch *, uint16_t, sd_control_step *);
bool sd_launch_get_op(const sd_controls_launch *, uint16_t, sd_launch_op *);
#endif
