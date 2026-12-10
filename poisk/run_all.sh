#!/usr/bin/env bash
# Сборка всех лабораторных «с нуля» и прогон тестового плана.
# Запуск из корня проекта:  ./run_all.sh
# Результат: test_results/<шаг>.txt — вывод каждого шага отдельно,
#            test_results/summary.txt — итог по шагам (OK / FAIL).
# Код возврата 1, если хотя бы один шаг не прошёл.
set -u
cd "$(dirname "$0")"
ROOT="$(pwd)"
OUT="$ROOT/test_results"
rm -rf "$OUT"
mkdir -p "$OUT"
FAILED=0

# step <имя> <каталог> <команда...>: выполняет команду в каталоге лабы,
# пишет вывод в test_results/<имя>.txt и строку в summary.
step() {
    local name="$1" dir="$2"
    shift 2
    printf '%-28s ' "$name"
    if (cd "$ROOT/$dir" && "$@") >"$OUT/$name.txt" 2>&1; then
        echo "OK"
        echo "OK    $name" >>"$OUT/summary.txt"
    else
        echo "FAIL (см. test_results/$name.txt)"
        echo "FAIL  $name" >>"$OUT/summary.txt"
        FAILED=1
    fi
}

# Python-окружение для ДЗ1–ДЗ2 (создаётся один раз).
if [ ! -x hw2/.venv/bin/python ]; then
    python3 -m venv hw2/.venv && hw2/.venv/bin/pip install -q -r hw2/requirements.txt
fi
PY="$ROOT/hw2/.venv/bin/python"

echo "== ДЗ1. Корпус"
step hw1_stats             hw1 "$PY" stats.py
step hw1_qrels             hw1 "$PY" make_qrels.py

echo "== ДЗ2. Поисковый робот"
step hw2_unittest          hw2 "$PY" -m unittest -v

echo "== ДЗ3. Токенизация, стемминг, закон Ципфа"
step hw3_build             hw3 make clean all
step hw3_tests             hw3 ./tests
step hw3_experiments       hw3 ./experiments

echo "== ДЗ4. Булев индекс и булев поиск"
step hw4_build             hw4 make clean all
step hw4_indexer           hw4 ./indexer
step hw4_tests             hw4 ./tests

echo "== ДЗ5. Прыжки по индексу"
step hw5_build             hw5 make clean all
step hw5_benchmark         hw5 ./benchmark

echo "== ДЗ6. Сжатие индекса"
step hw6_build             hw6 make clean all
step hw6_indexer           hw6 ./indexer
step hw6_tests             hw6 ./tests
step hw6_evaluate          hw6 ./evaluate
step hw6_benchmark         hw6 ./benchmark

echo "== ДЗ7. TF-IDF"
step hw7_build             hw7 make clean all
step hw7_tests             hw7 ./tests
step hw7_evaluate          hw7 ./evaluate

echo
cat "$OUT/summary.txt" | awk '{c[$1]++} END {printf "Итог: OK %d, FAIL %d\n", c["OK"], c["FAIL"]}' | tee -a "$OUT/summary.txt"
exit $FAILED
