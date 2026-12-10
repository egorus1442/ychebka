#include <cstdio>
#include <cmath>

int main() {
    float a, b, c;
    if (scanf("%f %f %f", &a, &b, &c) != 3) {
        fprintf(stderr, "ERROR: expected three numbers a b c\n");
        return 0;
    }

    if (a == 0) {
        if (b == 0)
            printf(c == 0 ? "any\n" : "incorrect\n");
        else
            printf("%f\n", -c / b + 0.0f);
        return 0;
    }

    float d = b * b - 4 * a * c;
    if (d < 0)
        printf("imaginary\n");
    else if (d == 0)
        printf("%f\n", -b / (2 * a) + 0.0f);
    else
        printf("%f %f\n", (-b + sqrtf(d)) / (2 * a) + 0.0f, (-b - sqrtf(d)) / (2 * a) + 0.0f);

    return 0;
}
