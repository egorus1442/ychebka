#include <cstdio>
#include <cstdlib>

int main() {
    int n;
    if (scanf("%d", &n) != 1 || n < 0) {
        fprintf(stderr, "ERROR: invalid array size\n");
        return 0;
    }

    float *arr = (float *)malloc((n > 0 ? n : 1) * sizeof(float));
    if (arr == NULL) {
        fprintf(stderr, "ERROR: not enough memory\n");
        return 0;
    }

    for (int i = 0; i < n; i++) {
        if (scanf("%f", &arr[i]) != 1) {
            fprintf(stderr, "ERROR: expected %d numbers\n", n);
            free(arr);
            return 0;
        }
    }

    for (int i = 0; i < n - 1; i++) {
        bool swapped = false;
        for (int j = 0; j < n - 1 - i; j++) {
            if (arr[j] > arr[j + 1]) {
                float tmp = arr[j];
                arr[j] = arr[j + 1];
                arr[j + 1] = tmp;
                swapped = true;
            }
        }
        if (!swapped)
            break;
    }

    for (int i = 0; i < n; i++)
        printf(i ? " %e" : "%e", arr[i]);
    printf("\n");

    free(arr);
    return 0;
}
