// Пересечение списков документов с прыжками (skip pointers).
//
// В списке длины n каждая позиция, кратная шагу s (по умолчанию s = √n), имеет
// указатель на позицию i + s. Список лежит в массиве, поэтому указатель не
// хранится отдельно — это просто индекс i + s.
//
// Индекс и булев поиск — из ДЗ4; здесь подменяется только операция И.
#pragma once

#include "../hw4/bool_index.hpp"

const std::string INDEX_PATH = "../hw4/data/index.bin";

const size_t NO_SKIPS = 0;            // обычное слияние без прыжков
const size_t SQRT_STEP = size_t(-1);  // шаг √n — стандартный выбор

struct Stats {
    long comparisons = 0;  // сравнений номеров документов
    long skips = 0;        // выполненных прыжков
};

inline size_t skip_step(size_t n, size_t step) {
    if (step == NO_SKIPS) return 0;
    if (step == SQRT_STEP) return std::max<size_t>(1, size_t(std::sqrt(double(n))));
    return step;
}

// Алгоритм IntersectWithSkips: если на позиции i есть прыжок и его цель
// не больше текущего документа другого списка, прыгаем.
inline PostingList intersect_skips(const PostingList& a, const PostingList& b, size_t step, Stats& st) {
    PostingList out;
    size_t sa = skip_step(a.size(), step), sb = skip_step(b.size(), step);
    auto has_skip = [](size_t i, size_t s, size_t n) { return s > 1 && i % s == 0 && i + s < n; };
    auto le = [&](int x, int y) { ++st.comparisons; return x <= y; };

    size_t i = 0, j = 0;
    while (i < a.size() && j < b.size()) {
        ++st.comparisons;
        if (a[i] == b[j]) {
            out.push_back(a[i]);
            ++i, ++j;
        } else if (a[i] < b[j]) {
            if (has_skip(i, sa, a.size()) && le(a[i + sa], b[j])) {
                do i += sa, ++st.skips;
                while (has_skip(i, sa, a.size()) && le(a[i + sa], b[j]));
            } else {
                ++i;
            }
        } else {
            if (has_skip(j, sb, b.size()) && le(b[j + sb], a[i])) {
                do j += sb, ++st.skips;
                while (has_skip(j, sb, b.size()) && le(b[j + sb], a[i]));
            } else {
                ++j;
            }
        }
    }
    return out;
}

// Булев поиск ДЗ4, где операция И выполняется с прыжками и заданным шагом.
inline PostingList search_with_skips(const BoolIndex& index, const std::string& query, size_t step, Stats& st) {
    return index.search(query, [&](const PostingList& a, const PostingList& b) { return intersect_skips(a, b, step, st); });
}
