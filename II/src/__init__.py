import os
import warnings

# numpy 2.0 + Apple Accelerate выдаёт ложные FP-предупреждения в matmul (результаты корректны).
# Переменная окружения нужна, чтобы фильтр унаследовали процессы joblib (n_jobs=-1).
_MATMUL_FILTERS = [
    f"ignore:{msg} encountered in matmul:RuntimeWarning"
    for msg in ("divide by zero", "overflow", "invalid value")
]
os.environ["PYTHONWARNINGS"] = ",".join(_MATMUL_FILTERS)
warnings.filterwarnings("ignore", message=".*encountered in matmul", category=RuntimeWarning)
