// Сравнение пересечения списков с прыжками и без.
// Запуск: ./benchmark
#include <chrono>
#include <cstdio>
#include <random>

#include "skips.hpp"

// Запросы к реальному корпусу (слова через пробел = И): редкое + частое слово
// и несколько частых слов.
const std::vector<std::string> QUERIES = {
    "сом рыба", "акула вода", "байкал рыба", "амур река", "тунец океан", "аквариум рыба", "нерест икра",
    "вода тело рыба",
};

const int N_DOCS = 1'000'000;

// Случайный отсортированный список: каждый документ попадает в него
// с вероятностью length / N_DOCS.
PostingList random_list(int length, std::mt19937& rng) {
    std::bernoulli_distribution take(double(length) / N_DOCS);
    PostingList list;
    for (int d = 0; d < N_DOCS; ++d)
        if (take(rng)) list.push_back(d);
    return list;
}

// Среднее время одного пересечения в миллисекундах.
double time_ms(const PostingList& a, const PostingList& b, size_t step, Stats& st) {
    const int repeats = 50;
    auto start = std::chrono::steady_clock::now();
    for (int r = 0; r < repeats; ++r) {
        Stats one;
        intersect_skips(a, b, step, one);
        if (r == 0) st = one;
    }
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count() / repeats;
}

int main() {
    // 1. Реальный корпус: результаты с прыжками и без должны совпадать.
    BoolIndex index = BoolIndex::load(INDEX_PATH);
    printf("## Реальный корпус (%zu документов)\n", index.doc_ids.size());
    printf("| Запрос | Длины списков | Найдено | Сравнений без прыжков | Сравнений с прыжками | Прыжков |\n");
    printf("|---|---|---:|---:|---:|---:|\n");
    for (const auto& q : QUERIES) {
        Stats plain, skips;
        auto r1 = search_with_skips(index, q, NO_SKIPS, plain);
        auto r2 = search_with_skips(index, q, SQRT_STEP, skips);
        if (r1 != r2 || r1 != index.search(q)) printf("ОШИБКА: результаты различаются для «%s»\n", q.c_str());
        std::string sizes;
        for (const auto& w : tok::tokenize(q))
            sizes += (sizes.empty() ? "" : " / ") + std::to_string(index.terms.at(tok::stem(w)).size());
        printf("| %s | %s | %zu | %ld | %ld | %ld |\n", q.c_str(), sizes.c_str(), r1.size(), plain.comparisons,
               skips.comparisons, skips.skips);
    }

    // 2. Длинные случайные списки: 1 000 000 документов.
    std::mt19937 rng(42);
    PostingList longest = random_list(500'000, rng);
    printf("\n## Случайные списки, %d документов, длинный список ≈ %zu\n", N_DOCS, longest.size());
    printf("| Короткий список | Сравнений без прыжков | Сравнений с прыжками | Прыжков | Время без, мс | Время с, мс | Ускорение |\n");
    printf("|---:|---:|---:|---:|---:|---:|---:|\n");
    for (int length : {100, 1'000, 10'000, 100'000, 500'000}) {
        PostingList shorter = random_list(length, rng);
        Stats plain, skips;
        double t_plain = time_ms(shorter, longest, NO_SKIPS, plain);
        double t_skips = time_ms(shorter, longest, SQRT_STEP, skips);
        printf("| %zu | %ld | %ld | %ld | %.3f | %.3f | %.1f× |\n", shorter.size(), plain.comparisons,
               skips.comparisons, skips.skips, t_plain, t_skips, t_plain / t_skips);
    }

    // 3. Влияние шага прыжка: короткий список 1000, длинный 500 000.
    PostingList shorter = random_list(1'000, rng);
    printf("\n## Шаг прыжка (списки %zu и %zu)\n", shorter.size(), longest.size());
    printf("| Шаг | Сравнений | Прыжков | Время, мс |\n|---|---:|---:|---:|\n");
    std::vector<std::pair<std::string, size_t>> steps = {
        {"без прыжков", NO_SKIPS}, {"4", 4}, {"22", 22}, {"64", 64}, {"√n", SQRT_STEP}, {"5000", 5'000}};
    for (const auto& [name, step] : steps) {
        Stats st;
        double t = time_ms(shorter, longest, step, st);
        printf("| %s | %ld | %ld | %.3f |\n", name.c_str(), st.comparisons, st.skips, t);
    }
}
