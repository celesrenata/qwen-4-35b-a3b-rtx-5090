// STREAM-triad host DRAM load: stream_load THREADS SECONDS. Prints the achieved GB/s. Used by LV-04 to share host DRAM bandwidth with the PLE gather.
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#define N (64UL << 20)   // 64 Mi doubles = 512 MiB per array
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
static double secs; static double bytes[64];
static void* run(void* p) {
    long id = (long) p;
    double *a = malloc(N * 8), *b = malloc(N * 8), *c = malloc(N * 8);
    for (size_t i = 0; i < N; ++i) { a[i] = 0; b[i] = 1; c[i] = 2; }
    double t0 = now(); double moved = 0;
    while (now() - t0 < secs) { for (size_t i = 0; i < N; ++i) a[i] = b[i] + 3.0 * c[i]; moved += 3.0 * N * 8; }
    bytes[id] = moved / (now() - t0);
    return (void*) (size_t) (a[N / 2] > 1e300);
}
int main(int argc, char** argv) {
    int n = argc > 1 ? atoi(argv[1]) : 4; secs = argc > 2 ? atof(argv[2]) : 60; pthread_t th[64];
    for (long i = 0; i < n; ++i) pthread_create(&th[i], 0, run, (void*) i);
    double tot = 0; for (int i = 0; i < n; ++i) { pthread_join(th[i], 0); tot += bytes[i]; }
    printf("stream_load threads=%d GB/s=%.1f\n", n, tot / 1e9); return 0;
}
