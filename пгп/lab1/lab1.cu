#include <cstdio>
#include <cstdlib>
#include <cmath>

#define BLOCKS 256
#define THREADS 256

#define CSC(call)                                                         \
    do {                                                                  \
        cudaError_t err = call;                                           \
        if (err != cudaSuccess) {                                         \
            fprintf(stderr, "ERROR: %s at %s:%d\n",                       \
                    cudaGetErrorString(err), __FILE__, __LINE__);         \
            free(host);                                                   \
            cudaFree(dev);                                                \
            return 0;                                                     \
        }                                                                 \
    } while (0)

__global__ void abs_kernel(double *arr, int n) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    int offset = blockDim.x * gridDim.x;
    for (int i = idx; i < n; i += offset)
        arr[i] = fabs(arr[i]);
}

int main() {
    double *host = NULL;
    double *dev = NULL;

    int n;
    if (scanf("%d", &n) != 1 || n < 0) {
        fprintf(stderr, "ERROR: invalid vector size\n");
        return 0;
    }
    if (n == 0) {
        printf("\n");
        return 0;
    }

    host = (double *)malloc(n * sizeof(double));
    if (host == NULL) {
        fprintf(stderr, "ERROR: not enough host memory\n");
        return 0;
    }
    for (int i = 0; i < n; i++) {
        if (scanf("%lf", &host[i]) != 1) {
            fprintf(stderr, "ERROR: expected %d numbers\n", n);
            free(host);
            return 0;
        }
    }

    CSC(cudaMalloc(&dev, n * sizeof(double)));
    CSC(cudaMemcpy(dev, host, n * sizeof(double), cudaMemcpyHostToDevice));

    abs_kernel<<<BLOCKS, THREADS>>>(dev, n);
    CSC(cudaGetLastError());

    CSC(cudaMemcpy(host, dev, n * sizeof(double), cudaMemcpyDeviceToHost));
    CSC(cudaFree(dev));
    dev = NULL;

    for (int i = 0; i < n; i++)
        printf(i ? " %.10e" : "%.10e", host[i]);
    printf("\n");

    free(host);
    return 0;
}
