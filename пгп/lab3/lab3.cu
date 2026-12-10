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

#define MAXC 32

__constant__ double c_avg[MAXC][3];
__constant__ double c_inv[MAXC][9];  // обратные ковариационные матрицы
__constant__ double c_logdet[MAXC];  // log(|det(cov)|)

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

int main() {
    char in[4096], outp[4096];
    int w, h, nc;
    CHECK(scanf("%4095s %4095s", in, outp) == 2, "expected input and output paths");

    FILE *f = fopen(in, "rb");
    CHECK(f != NULL, "cannot open input file");
    CHECK(fread(&w, sizeof(int), 1, f) == 1 && fread(&h, sizeof(int), 1, f) == 1,
          "cannot read image size");
    CHECK(w > 0 && h > 0 && (long long)w * h <= 400000000, "bad image size");
    int n = w * h;
    uchar4 *data = (uchar4 *)malloc(sizeof(uchar4) * n);
    CHECK(data != NULL, "not enough host memory");
    CHECK(fread(data, sizeof(uchar4), n, f) == (size_t)n, "image data is truncated");
    fclose(f);

    CHECK(scanf("%d", &nc) == 1 && nc > 0 && nc <= MAXC, "bad number of classes");
    double avg[MAXC][3] = {}, inv[MAXC][9], logdet[MAXC];
    for (int j = 0; j < nc; j++) {
        int np;
        CHECK(scanf("%d", &np) == 1 && np > 0, "bad number of sample pixels");
        double m[9] = {};  // сумма p * p^T, затем ковариационная матрица
        for (int i = 0; i < np; i++) {
            int x, y;
            CHECK(scanf("%d %d", &x, &y) == 2, "cannot read pixel coordinates");
            CHECK(x >= 0 && x < w && y >= 0 && y < h, "pixel coordinates out of image");
            uchar4 q = data[y * w + x];
            double p[3] = {(double)q.x, (double)q.y, (double)q.z};
            for (int r = 0; r < 3; r++) {
                avg[j][r] += p[r];
                for (int c = 0; c < 3; c++)
                    m[r * 3 + c] += p[r] * p[c];
            }
        }
        for (int r = 0; r < 3; r++) avg[j][r] /= np;
        // cov = (sum p * p^T - np * avg * avg^T) / (np - 1)
        for (int r = 0; r < 3; r++)
            for (int c = 0; c < 3; c++)
                m[r * 3 + c] = (m[r * 3 + c] - np * avg[j][r] * avg[j][c]) / (np - 1);

        // обратная матрица 3x3 через алгебраические дополнения
        double det = m[0] * (m[4] * m[8] - m[5] * m[7])
                   - m[1] * (m[3] * m[8] - m[5] * m[6])
                   + m[2] * (m[3] * m[7] - m[4] * m[6]);
        logdet[j] = log(fabs(det));
        inv[j][0] =  (m[4] * m[8] - m[5] * m[7]) / det;
        inv[j][1] = -(m[1] * m[8] - m[2] * m[7]) / det;
        inv[j][2] =  (m[1] * m[5] - m[2] * m[4]) / det;
        inv[j][3] = -(m[3] * m[8] - m[5] * m[6]) / det;
        inv[j][4] =  (m[0] * m[8] - m[2] * m[6]) / det;
        inv[j][5] = -(m[0] * m[5] - m[2] * m[3]) / det;
        inv[j][6] =  (m[3] * m[7] - m[4] * m[6]) / det;
        inv[j][7] = -(m[0] * m[7] - m[1] * m[6]) / det;
        inv[j][8] =  (m[0] * m[4] - m[1] * m[3]) / det;
    }

    CSC(cudaMemcpyToSymbol(c_avg, avg, sizeof(avg)));
    CSC(cudaMemcpyToSymbol(c_inv, inv, sizeof(inv)));
    CSC(cudaMemcpyToSymbol(c_logdet, logdet, sizeof(logdet)));

    uchar4 *dev;
    CSC(cudaMalloc(&dev, sizeof(uchar4) * n));
    CSC(cudaMemcpy(dev, data, sizeof(uchar4) * n, cudaMemcpyHostToDevice));

    classify<<<256, 256>>>(dev, n, nc);
    CSC(cudaGetLastError());

    CSC(cudaMemcpy(data, dev, sizeof(uchar4) * n, cudaMemcpyDeviceToHost));
    CSC(cudaFree(dev));

    f = fopen(outp, "wb");
    CHECK(f != NULL, "cannot open output file");
    CHECK(fwrite(&w, sizeof(int), 1, f) == 1 && fwrite(&h, sizeof(int), 1, f) == 1 &&
          fwrite(data, sizeof(uchar4), n, f) == (size_t)n,
          "cannot write output file");
    fclose(f);

    free(data);
    return 0;
}
