/* SPDX-License-Identifier: MIT */
#ifndef SPECTRUMDECK_NATIVE_IOCTL_SERVICE_H
#define SPECTRUMDECK_NATIVE_IOCTL_SERVICE_H
#include <stdbool.h>
#include <stdint.h>
/* Existing native IOCTL relative offsets, NOT the diagnostic transport bank.
 * READ 0x24 = error; WRITE 0x24 = guest routing index. No absolute base here. */
enum { SD_NATIVE_SIZE=0x00, SD_NATIVE_OFFSET_HI=0x04, SD_NATIVE_OFFSET_LO=0x08,
 SD_NATIVE_SLOT=0x0c, SD_NATIVE_DOWNLOAD=0x10, SD_NATIVE_COMPLETE=0x20,
 SD_NATIVE_ERROR_INDEX=0x24, SD_NATIVE_STEP_MAX=8 };
typedef struct {
 /* Bounded serialized hooks. claim succeeds only with exclusive native lifetime
  * ownership AND a truly idle loader, request/old-request low, completion clear.
  * It must exclude companion use while owned. release is bounded; false retains
  * ownership with no release side effect (e.g. shared transport still draining).
  * False writes mean NO side effect, never ambiguous completion. */
 bool (*claim)(void *);
 bool (*release)(void *);
 bool (*read)(void *,uint32_t relative,uint32_t *);
 bool (*write)(void *,uint32_t relative,uint32_t);
} sd_native_ioctl_ops;
typedef struct {
 uint64_t offset;uint32_t bytes;uint16_t slot;uint8_t index;
 bool filename; /* GETFILE sentinel path: offset/bytes must be zero. */
} sd_native_ioctl_request;
typedef enum { SD_NATIVE_IDLE, SD_NATIVE_PENDING, SD_NATIVE_OK,
 SD_NATIVE_REMOTE_ERROR, SD_NATIVE_CANCELED, SD_NATIVE_TIMEOUT } sd_native_ioctl_result;
typedef struct {
 sd_native_ioctl_ops ops;void *context;sd_native_ioctl_request request;
 uint32_t started_ms,timeout_ms;sd_native_ioctl_result result,abort_result;
 uint8_t phase,remote_error;bool owned,issued,io_failed;
} sd_native_ioctl_service;
/* Pure init, only for fresh/unowned storage; never reinitialize to cancel. */
bool sd_native_ioctl_init(sd_native_ioctl_service *,sd_native_ioctl_ops,void *);
/* Queue one immutable request; does no I/O. Timeout is explicitly supplied,
 * 1..INT32_MAX ms. Native low-offset 0xffffffff is reserved for GETFILE. */
bool sd_native_ioctl_begin(sd_native_ioctl_service *,sd_native_ioctl_request,uint32_t now_ms,uint32_t timeout_ms);
void sd_native_ioctl_cancel(sd_native_ioctl_service *);
/* <=min(budget,8) total hook calls, no polling spin. A failed/busy callback or
 * incomplete hardware poll returns immediately. Caller supplies a working,
 * wrap-safe clock and interleaves input/companion work. Count is not a deadline.
 * Native hardware has no safe cancel: after issue, cancellation/timeout keeps
 * ownership until real completion + error read + request-low + ACK + clear.
 * Caller must hold/reset the guest around partially loaded launch images. */
sd_native_ioctl_result sd_native_ioctl_step(sd_native_ioctl_service *,uint32_t now_ms,uint32_t budget);
#endif
