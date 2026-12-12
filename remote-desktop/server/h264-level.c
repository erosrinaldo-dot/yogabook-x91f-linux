/* SPDX-License-Identifier: GPL-2.0-or-later
 *
 * LD_PRELOAD shim for krdpserver (KPipeWire 6.3, libx264 encoder).
 * KPipeWire 6.3 opens libx264 with a 1/1000 time base and no frame rate, so
 * x264 assumes 1000 fps and announces H.264 level 6.2, which OpenH264 based
 * clients refuse. Force level 5.1 before the encoder is opened.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>

extern int av_opt_set_int(void *obj, const char *name, int64_t val, int flags);

int avcodec_open2(void *ctx, const void *codec, void **options)
{
    static int (*real)(void *, const void *, void **);

    if (!real)
        real = (int (*)(void *, const void *, void **))dlsym(RTLD_NEXT, "avcodec_open2");
    av_opt_set_int(ctx, "level", 51, 0);
    return real(ctx, codec, options);
}
