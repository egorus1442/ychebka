#include <cstdio>
#include <cstdlib>
#include <cmath>

#define CSC(call)                                                         \
    do {                                                                  \
        cudaError_t err = call;                                           \
        if (err != cudaSuccess) {                                         \
            fprintf(stderr, "ERROR: %s at %s:%d\n",                       \
                    cudaGetErrorString(err), __FILE__, __LINE__);         \
            exit(0);                                                      \
        }                                                                 \
    } while (0)

#define CHECK(cond, msg)                                                  \
    do {                                                                  \
        if (!(cond)) {                                                    \
            fprintf(stderr, "ERROR: %s\n", msg);                          \
            exit(0);                                                      \
        }                                                                 \
    } while (0)

#define Y(x, y) bright(tex2D<uchar4>(tex, (x), (y)))

__device__ float bright(uchar4 p) {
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

int main() {
    char in[4096], outp[4096];
    int w, h;
    CHECK(scanf("%4095s %4095s", in, outp) == 2, "expected input and output paths");

    FILE *f = fopen(in, "rb");
    CHECK(f != NULL, "cannot open input file");
    CHECK(fread(&w, sizeof(int), 1, f) == 1 && fread(&h, sizeof(int), 1, f) == 1,
          "cannot read image size");
    CHECK(w > 0 && h > 0 && w < 65536 && h < 65536, "bad image size");
    uchar4 *data = (uchar4 *)malloc(sizeof(uchar4) * w * h);
    CHECK(data != NULL, "not enough host memory");
    CHECK(fread(data, sizeof(uchar4), (size_t)w * h, f) == (size_t)w * h,
          "image data is truncated");
    fclose(f);

    cudaArray *arr;
    cudaChannelFormatDesc ch = cudaCreateChannelDesc<uchar4>();
    CSC(cudaMallocArray(&arr, &ch, w, h));
    CSC(cudaMemcpy2DToArray(arr, 0, 0, data, w * sizeof(uchar4),
                            w * sizeof(uchar4), h, cudaMemcpyHostToDevice));

    cudaResourceDesc res = {};
    res.resType = cudaResourceTypeArray;
    res.res.array.array = arr;

    cudaTextureDesc td = {};
    td.addressMode[0] = cudaAddressModeClamp;  // выход за границу -> граничный пиксель
    td.addressMode[1] = cudaAddressModeClamp;
    td.filterMode = cudaFilterModePoint;
    td.readMode = cudaReadModeElementType;

    cudaTextureObject_t tex = 0;
    CSC(cudaCreateTextureObject(&tex, &res, &td, NULL));

    uchar4 *dev;
    CSC(cudaMalloc(&dev, sizeof(uchar4) * w * h));

    sobel<<<dim3(16, 16), dim3(32, 32)>>>(tex, dev, w, h);
    CSC(cudaGetLastError());

    CSC(cudaMemcpy(data, dev, sizeof(uchar4) * w * h, cudaMemcpyDeviceToHost));

    CSC(cudaDestroyTextureObject(tex));
    CSC(cudaFreeArray(arr));
    CSC(cudaFree(dev));

    f = fopen(outp, "wb");
    CHECK(f != NULL, "cannot open output file");
    CHECK(fwrite(&w, sizeof(int), 1, f) == 1 && fwrite(&h, sizeof(int), 1, f) == 1 &&
          fwrite(data, sizeof(uchar4), (size_t)w * h, f) == (size_t)w * h,
          "cannot write output file");
    fclose(f);

    free(data);
    return 0;
}
