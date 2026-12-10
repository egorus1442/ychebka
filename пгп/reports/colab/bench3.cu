#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <chrono>

#define CSC(call)                                                         \
    do {                                                                  \
        cudaError_t err = call;                                           \
        if (err != cudaSuccess) {                                         \
            fprintf(stderr, "ERROR: %s at %s:%d\n",                       \
                    cudaGetErrorString(err), __FILE__, __LINE__);         \
            exit(0);                                                      \
        }                                                                 \
    } while (0)

#define MAXC 32
#define NC 8

__constant__ double c_avg[MAXC][3];
__constant__ double c_inv[MAXC][9];
__constant__ double c_logdet[MAXC];
double h_avg[MAXC][3], h_inv[MAXC][9], h_logdet[MAXC];

__global__ void classify(uchar4 *data, int n, int nc) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    int offset = blockDim.x * gridDim.x;
    for (int i = idx; i < n; i += offset) {
        uchar4 p = data[i];
        int best = 0;
        double best_d = 0;
        for (int j = 0; j < nc; j++) {
            double d[3] = {p.x - c_avg[j][0], p.y - c_avg[j][1], p.z - c_avg[j][2]};
            double dist = c_logdet[j];
            for (int r = 0; r < 3; r++)
                for (int c = 0; c < 3; c++)
                    dist += d[r] * c_inv[j][r * 3 + c] * d[c];
            if (j == 0 || dist < best_d) {
                best = j;
                best_d = dist;
            }
        }
        data[i].w = best;
    }
}

void classify_cpu(uchar4 *data, int n, int nc) {
    for (int i = 0; i < n; i++) {
        uchar4 p = data[i];
        int best = 0;
        double best_d = 0;
        for (int j = 0; j < nc; j++) {
            double d[3] = {p.x - h_avg[j][0], p.y - h_avg[j][1], p.z - h_avg[j][2]};
            double dist = h_logdet[j];
            for (int r = 0; r < 3; r++)
                for (int c = 0; c < 3; c++)
                    dist += d[r] * h_inv[j][r * 3 + c] * d[c];
            if (j == 0 || dist < best_d) {
                best = j;
                best_d = dist;
            }
        }
        data[i].w = best;
    }
}

int main() {
    cudaDeviceProp p;
    CSC(cudaGetDeviceProperties(&p, 0));
    printf("GPU: %s\n", p.name);
    printf("Compute capability: %d.%d\n", p.major, p.minor);
    printf("Global memory: %zu\n", p.totalGlobalMem);
    printf("Shared memory per block: %zu\n", p.sharedMemPerBlock);
    printf("Constant memory: %zu\n", p.totalConstMem);
    printf("Registers per block: %d\n", p.regsPerBlock);
    printf("Max threads per block: %d (%d, %d, %d)\n", p.maxThreadsPerBlock,
           p.maxThreadsDim[0], p.maxThreadsDim[1], p.maxThreadsDim[2]);
    printf("Max grid: (%d, %d, %d)\n", p.maxGridSize[0], p.maxGridSize[1], p.maxGridSize[2]);
    printf("Multiprocessors: %d\n\n", p.multiProcessorCount);

    // 8 классов: средние разнесены по кубу RGB, ковариации диагональные
    for (int j = 0; j < NC; j++) {
        for (int k = 0; k < 3; k++) h_avg[j][k] = ((j >> k) & 1) ? 200 : 50;
        for (int k = 0; k < 9; k++) h_inv[j][k] = (k % 4 == 0) ? 1.0 / (100 + 10 * j) : 0;
        h_logdet[j] = 3 * log(100.0 + 10 * j);
    }
    CSC(cudaMemcpyToSymbol(c_avg, h_avg, sizeof(h_avg)));
    CSC(cudaMemcpyToSymbol(c_inv, h_inv, sizeof(h_inv)));
    CSC(cudaMemcpyToSymbol(c_logdet, h_logdet, sizeof(h_logdet)));

    const int sizes[] = {10000, 1000000, 10000000, 100000000, 400000000};  // пикселей
    const int cfg[][2] = {{1, 32}, {32, 32}, {64, 64}, {128, 128},
                          {256, 256}, {512, 512}, {1024, 1024}};
    const int ncfg = sizeof(cfg) / sizeof(cfg[0]);
    const int reps = 5;
    const int maxn = sizes[4];

    uchar4 *host = (uchar4 *)malloc(sizeof(uchar4) * maxn);
    srand(42);
    for (int i = 0; i < maxn; i++)
        host[i] = make_uchar4(rand() % 256, rand() % 256, rand() % 256, 0);
    uchar4 *dev;
    CSC(cudaMalloc(&dev, sizeof(uchar4) * maxn));
    CSC(cudaMemcpy(dev, host, sizeof(uchar4) * maxn, cudaMemcpyHostToDevice));

    cudaEvent_t start, stop;
    CSC(cudaEventCreate(&start));
    CSC(cudaEventCreate(&stop));

    printf("Time in ms (average of %d runs), %d classes, n = pixels\n", reps, NC);
    printf("%-14s", "config");
    for (int n : sizes) printf("%14d", n);
    printf("\n");

    for (int c = 0; c < ncfg; c++) {
        char name[32];
        snprintf(name, sizeof(name), "<<<%d,%d>>>", cfg[c][0], cfg[c][1]);
        printf("%-14s", name);
        for (int n : sizes) {
            float total = 0;
            for (int r = 0; r < reps; r++) {
                CSC(cudaEventRecord(start));
                classify<<<cfg[c][0], cfg[c][1]>>>(dev, n, NC);
                CSC(cudaEventRecord(stop));
                CSC(cudaEventSynchronize(stop));
                CSC(cudaGetLastError());
                float ms;
                CSC(cudaEventElapsedTime(&ms, start, stop));
                total += ms;
            }
            printf("%14.4f", total / reps);
        }
        printf("\n");
    }

    printf("%-14s", "CPU");
    for (int n : sizes) {
        int cpureps = n >= 10000000 ? 1 : reps;
        double total = 0;
        for (int r = 0; r < cpureps; r++) {
            auto t0 = std::chrono::high_resolution_clock::now();
            classify_cpu(host, n, NC);
            auto t1 = std::chrono::high_resolution_clock::now();
            total += std::chrono::duration<double, std::milli>(t1 - t0).count();
        }
        printf("%14.4f", total / cpureps);
    }
    printf("\n");

    free(host);
    CSC(cudaFree(dev));
    return 0;
}
