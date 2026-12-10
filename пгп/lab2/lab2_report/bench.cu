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

#define Y(x, y) bright(tex2D<uchar4>(tex, (x), (y)))

__host__ __device__ float bright(uchar4 p) {
    return 0.299f * p.x + 0.587f * p.y + 0.114f * p.z;
}

__global__ void sobel(cudaTextureObject_t tex, uchar4 *out, int w, int h) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    int idy = blockIdx.y * blockDim.y + threadIdx.y;
    int offsetx = blockDim.x * gridDim.x;
    int offsety = blockDim.y * gridDim.y;
    for (int y = idy; y < h; y += offsety)
        for (int x = idx; x < w; x += offsetx) {
            float gx = Y(x + 1, y - 1) + 2 * Y(x + 1, y) + Y(x + 1, y + 1)
                     - Y(x - 1, y - 1) - 2 * Y(x - 1, y) - Y(x - 1, y + 1);
            float gy = Y(x - 1, y + 1) + 2 * Y(x, y + 1) + Y(x + 1, y + 1)
                     - Y(x - 1, y - 1) - 2 * Y(x, y - 1) - Y(x + 1, y - 1);
            unsigned char g = (unsigned char)fminf(255.0f, sqrtf(gx * gx + gy * gy));
            out[y * w + x] = make_uchar4(g, g, g, 0);
        }
}

void sobel_cpu(const uchar4 *in, uchar4 *out, int w, int h) {
    auto Yc = [&](int x, int y) {
        x = x < 0 ? 0 : (x >= w ? w - 1 : x);
        y = y < 0 ? 0 : (y >= h ? h - 1 : y);
        return bright(in[(size_t)y * w + x]);
    };
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            float gx = Yc(x + 1, y - 1) + 2 * Yc(x + 1, y) + Yc(x + 1, y + 1)
                     - Yc(x - 1, y - 1) - 2 * Yc(x - 1, y) - Yc(x - 1, y + 1);
            float gy = Yc(x - 1, y + 1) + 2 * Yc(x, y + 1) + Yc(x + 1, y + 1)
                     - Yc(x - 1, y - 1) - 2 * Yc(x, y - 1) - Yc(x + 1, y - 1);
            unsigned char g = (unsigned char)fminf(255.0f, sqrtf(gx * gx + gy * gy));
            out[(size_t)y * w + x] = make_uchar4(g, g, g, 0);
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

    const int sizes[] = {100, 1000, 5000, 10000};  // картинки size x size
    // {blocks.x, blocks.y, threads.x, threads.y}: всего блоков x нитей в блоке
    const int cfg[][4] = {{1, 1, 32, 1},   {8, 4, 8, 4},     {8, 8, 8, 8},
                          {16, 8, 16, 8},  {16, 16, 16, 16}, {32, 16, 32, 16},
                          {32, 32, 32, 32}};
    const int ncfg = sizeof(cfg) / sizeof(cfg[0]);
    const int reps = 5;

    const int maxs = sizes[3];
    size_t maxcnt = (size_t)maxs * maxs;
    uchar4 *host = (uchar4 *)malloc(maxcnt * sizeof(uchar4));
    uchar4 *res = (uchar4 *)malloc(maxcnt * sizeof(uchar4));
    srand(42);
    for (size_t i = 0; i < maxcnt; i++)
        host[i] = make_uchar4(rand() % 256, rand() % 256, rand() % 256, 0);

    printf("Time in ms (average of %d runs), image size x size\n", reps);
    printf("%-26s", "config");
    for (int s : sizes) printf("%12d", s);
    printf("\n");

    cudaEvent_t start, stop;
    CSC(cudaEventCreate(&start));
    CSC(cudaEventCreate(&stop));

    float gpu[16][4];
    for (int si = 0; si < 4; si++) {
        int w = sizes[si], h = sizes[si];
        cudaArray *arr;
        cudaChannelFormatDesc ch = cudaCreateChannelDesc<uchar4>();
        CSC(cudaMallocArray(&arr, &ch, w, h));
        CSC(cudaMemcpy2DToArray(arr, 0, 0, host, w * sizeof(uchar4),
                                w * sizeof(uchar4), h, cudaMemcpyHostToDevice));
        cudaResourceDesc rd = {};
        rd.resType = cudaResourceTypeArray;
        rd.res.array.array = arr;
        cudaTextureDesc td = {};
        td.addressMode[0] = cudaAddressModeClamp;
        td.addressMode[1] = cudaAddressModeClamp;
        td.filterMode = cudaFilterModePoint;
        td.readMode = cudaReadModeElementType;
        cudaTextureObject_t tex = 0;
        CSC(cudaCreateTextureObject(&tex, &rd, &td, NULL));
        uchar4 *dev;
        CSC(cudaMalloc(&dev, sizeof(uchar4) * w * h));

        for (int c = 0; c < ncfg; c++) {
            dim3 b(cfg[c][0], cfg[c][1]), t(cfg[c][2], cfg[c][3]);
            float total = 0;
            for (int r = 0; r < reps; r++) {
                CSC(cudaEventRecord(start));
                sobel<<<b, t>>>(tex, dev, w, h);
                CSC(cudaEventRecord(stop));
                CSC(cudaEventSynchronize(stop));
                CSC(cudaGetLastError());
                float ms;
                CSC(cudaEventElapsedTime(&ms, start, stop));
                total += ms;
            }
            gpu[c][si] = total / reps;
        }
        CSC(cudaDestroyTextureObject(tex));
        CSC(cudaFreeArray(arr));
        CSC(cudaFree(dev));
    }

    for (int c = 0; c < ncfg; c++) {
        char name[64];
        snprintf(name, sizeof(name), "<<<(%d,%d),(%d,%d)>>>",
                 cfg[c][0], cfg[c][1], cfg[c][2], cfg[c][3]);
        printf("%-26s", name);
        for (int si = 0; si < 4; si++) printf("%12.4f", gpu[c][si]);
        printf("\n");
    }

    printf("%-26s", "CPU");
    for (int s : sizes) {
        double total = 0;
        int cpureps = s >= 5000 ? 1 : reps;
        for (int r = 0; r < cpureps; r++) {
            auto t0 = std::chrono::high_resolution_clock::now();
            sobel_cpu(host, res, s, s);
            auto t1 = std::chrono::high_resolution_clock::now();
            total += std::chrono::duration<double, std::milli>(t1 - t0).count();
        }
        printf("%12.4f", total / cpureps);
    }
    printf("\n");

    free(host);
    free(res);
    return 0;
}
