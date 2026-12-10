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

__global__ void abs_kernel(double *arr, int n) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    int offset = blockDim.x * gridDim.x;
    for (int i = idx; i < n; i += offset)
        arr[i] = fabs(arr[i]);
}

void abs_cpu(double *arr, int n) {
    for (int i = 0; i < n; i++)
        arr[i] = fabs(arr[i]);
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

    const int sizes[] = {1000, 100000, 10000000, (1 << 25) - 1};
    const int cfg[][2] = {{1, 32}, {32, 32}, {64, 64}, {128, 128},
                          {256, 256}, {512, 512}, {1024, 1024}};
    const int ncfg = sizeof(cfg) / sizeof(cfg[0]);
    const int reps = 10;

    printf("Time in ms (average of %d runs)\n", reps);
    printf("%-12s", "config");
    for (int n : sizes) printf("%14d", n);
    printf("\n");

    const int maxn = sizes[3];
    double *host = (double *)malloc(maxn * sizeof(double));
    double *dev;
    CSC(cudaMalloc(&dev, maxn * sizeof(double)));
    srand(42);
    for (int i = 0; i < maxn; i++)
        host[i] = (rand() / (double)RAND_MAX - 0.5) * 2e6;

    cudaEvent_t start, stop;
    CSC(cudaEventCreate(&start));
    CSC(cudaEventCreate(&stop));

    for (int c = 0; c < ncfg; c++) {
        char name[32];
        snprintf(name, sizeof(name), "<<<%d,%d>>>", cfg[c][0], cfg[c][1]);
        printf("%-12s", name);
        for (int n : sizes) {
            float total = 0;
            for (int r = 0; r < reps; r++) {
                CSC(cudaMemcpy(dev, host, n * sizeof(double), cudaMemcpyHostToDevice));
                CSC(cudaEventRecord(start));
                abs_kernel<<<cfg[c][0], cfg[c][1]>>>(dev, n);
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

    double *tmp = (double *)malloc(maxn * sizeof(double));
    printf("%-12s", "CPU");
    for (int n : sizes) {
        double total = 0;
        for (int r = 0; r < reps; r++) {
            for (int i = 0; i < n; i++) tmp[i] = host[i];
            auto t0 = std::chrono::high_resolution_clock::now();
            abs_cpu(tmp, n);
            auto t1 = std::chrono::high_resolution_clock::now();
            total += std::chrono::duration<double, std::milli>(t1 - t0).count();
        }
        printf("%14.4f", total / reps);
    }
    printf("\n");

    free(tmp);
    free(host);
    CSC(cudaFree(dev));
    return 0;
}
