// Сравнение сжатого (d-gaps + VByte) и несжатого (uint32, формат ДЗ4) индекса:
// размер файла, скорость построения/сохранения и загрузки, байт на запись в
// зависимости от частоты термина.
// Запуск: ./benchmark
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <set>

#include "compressed_index.hpp"

template <class F>
double best_time(F func) {
    double best = 1e9;
    for (int run = 0; run < 3; ++run) {
        auto start = std::chrono::steady_clock::now();
        func();
        best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count());
    }
    return best;
}

// Каждый part-й документ корпуса (part = 1 — весь корпус).
std::vector<Doc> part_of(const std::vector<Doc>& docs, int part) {
    std::vector<Doc> out;
    for (size_t i = 0; i < docs.size(); i += part) out.push_back(docs[i]);
    return out;
}

// ---------------------------------------------------------------------------
// 1. Размер индекса и скорость: 1/16, 1/4 и весь реальный корпус.
// ---------------------------------------------------------------------------
void bench_size_and_speed(const std::vector<Doc>& corpus) {
    printf("## 1. Размер индекса и скорость (реальный корпус)\n\n");
    printf("| Корпус | Документов | Терминов | Несжатый, KB | Сжатый, KB | Сжатие | "
           "Построение+сохр., мс | Загрузка несжатого, мс | Загрузка сжатого, мс |\n");
    printf("|---|---:|---:|---:|---:|---:|---:|---:|---:|\n");
    const std::string unpath = "data/bench_uncompressed.bin", cpath = "data/bench_compressed.bin";
    for (int part : {16, 4, 1}) {
        auto docs = part_of(corpus, part);
        BoolIndex index = BoolIndex::build(docs);
        double t_build_save = best_time([&] {
            index = BoolIndex::build(docs);
            index.save(unpath);
            save_compressed(index, cpath);
        });
        size_t un_size = fs::file_size(unpath), c_size = fs::file_size(cpath);
        double t_load_un = best_time([&] { BoolIndex::load(unpath); });
        double t_load_c = best_time([&] { load_compressed(cpath); });
        std::string name = part == 1 ? "весь" : "1/" + std::to_string(part);
        printf("| %s | %zu | %zu | %.1f | %.1f | %.1f%% | %.2f | %.3f | %.3f |\n", name.c_str(), docs.size(),
               index.terms.size(), un_size / 1024.0, c_size / 1024.0, 100.0 * c_size / un_size, t_build_save * 1000,
               t_load_un * 1000, t_load_c * 1000);
    }
    fs::remove(unpath);
    fs::remove(cpath);
}

// ---------------------------------------------------------------------------
// 2. Байт на запись в зависимости от частоты термина: чем чаще слово
// встречается (гуще список), тем меньше d-gaps и тем лучше сжатие.
// ---------------------------------------------------------------------------
void bench_density(const std::vector<Doc>& corpus) {
    printf("\n## 2. Байт на запись в зависимости от частоты термина (реальный корпус)\n\n");
    printf("| Термин | Документов в списке | Байт в несжатом (×4) | Байт в сжатом | Байт на запись |\n");
    printf("|---|---:|---:|---:|---:|\n");
    BoolIndex index = BoolIndex::build(corpus);
    std::vector<std::pair<size_t, std::u32string>> by_len;
    for (const auto& [term, list] : index.terms) by_len.push_back({list.size(), term});
    std::sort(by_len.begin(), by_len.end());
    // Берём несколько термов с разной частотой: самый редкий, средний, самый частый, и ещё два промежуточных.
    std::vector<size_t> picks = {0, by_len.size() / 4, by_len.size() / 2, by_len.size() * 3 / 4, by_len.size() - 1};
    for (size_t p : picks) {
        const auto& [len, term] = by_len[p];
        const auto& list = index.terms.at(term);
        size_t bytes = comp::encode_postings(list).size();
        printf("| %s | %zu | %zu | %zu | %.2f |\n", tok::encode(term).c_str(), len, len * 4, bytes,
               double(bytes) / len);
    }
}

// ---------------------------------------------------------------------------
// 3. Плотность реальных списков. Выбираем шесть разных частот,
// ближайших к 1, 2, 6, 60, 600 и 3000 документам. Номера не генерируются.
// ---------------------------------------------------------------------------
void bench_real_lists(const std::vector<Doc>& corpus) {
    BoolIndex index = BoolIndex::build(corpus);
    printf("\n## 3. Плотность реальных списков (N = %zu документов)\n\n", corpus.size());
    printf("| Плотность | Документов в списке | Средний gap | Байт в несжатом (×4) | Байт в сжатом | "
           "Байт на запись | Сжатие |\n");
    printf("|---:|---:|---:|---:|---:|---:|---:|\n");
    std::set<size_t> used;
    std::string terms;
    for (size_t target : {1, 2, 6, 60, 600, 3000}) {
        auto best = index.terms.end();
        size_t distance = SIZE_MAX;
        for (auto it = index.terms.begin(); it != index.terms.end(); ++it) {
            if (used.count(it->second.size())) continue;
            size_t len = it->second.size();
            size_t diff = len > target ? len - target : target - len;
            if (diff < distance) best = it, distance = diff;
        }
        if (best == index.terms.end()) throw std::runtime_error("недостаточно разных частот в реальном корпусе");
        const auto& list = best->second;
        used.insert(list.size());
        size_t bytes = comp::encode_postings(list).size();
        // Сумма d-gaps равна последнему docID (первый gap отсчитывается от 0).
        double avg_gap = double(list.back()) / list.size();
        printf("| %.4f%% | %zu | %.1f | %zu | %zu | %.2f | %.1f%% |\n",
               100.0 * list.size() / corpus.size(), list.size(), avg_gap,
               list.size() * 4, bytes, double(bytes) / list.size(), 100.0 * bytes / (list.size() * 4));
        terms += (terms.empty() ? "" : ", ") + tok::encode(best->first);
    }
    printf("\nТермины по строкам: %s.\n", terms.c_str());
}

int main() {
    auto corpus = load_docs(DOCS_DIR);
    if (corpus.empty()) throw std::runtime_error("пустой корпус");
    fs::create_directories("data");
    bench_size_and_speed(corpus);
    bench_density(corpus);
    bench_real_lists(corpus);
}
