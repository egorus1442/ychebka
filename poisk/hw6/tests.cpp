// Тесты сжатия индекса.
// Тест 1: правильность VByte (put_vbyte / get_vbyte)
// Тест 2: правильность d-gaps (encode_postings / decode_postings)
// Тест 3: сжатый индекс после save_compressed + load_compressed совпадает с исходным
// Тест 4: поиск по сжатому индексу даёт тот же результат, что и обычный булев поиск (ДЗ4)
// Тест 5: степень сжатия не хуже порога (регрессия)
// Тест 6: скорость сохранения и загрузки сжатого индекса
// Запуск: ./tests  (код возврата 1, если хотя бы один тест не прошёл)
#include <chrono>
#include <cstdio>

#include "compressed_index.hpp"

int failed = 0, total = 0;

const char* mark(bool ok) {
    ++total, failed += !ok;
    return ok ? "✅" : "❌";
}

// Лучшее время из 3 запусков в секундах.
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

std::string part_name(int part) { return part == 1 ? "весь" : "1/" + std::to_string(part); }

// -----------------------------------------------------------------------------
// Тест 1: правильность VByte
// Граничные значения: 0 и 127 — один байт (старший бит 0 в последнем байте),
// 128 — ровно граница перехода на два байта, большие числа — несколько байт.
// -----------------------------------------------------------------------------
struct VByteCase {
    std::string what;
    uint32_t value;
    size_t expected_bytes;
};

const std::vector<VByteCase> VBYTE_CASES = {
    {"ноль", 0, 1},
    {"граница одного байта", 127, 1},
    {"переход на два байта", 128, 2},
    {"граница двух байт", 16383, 2},
    {"переход на три байта", 16384, 3},
    {"большое число", 1'000'000, 3},
    {"максимум uint32", 0xFFFFFFFFu, 5},
};

void test_vbyte() {
    printf("## Тест 1: правильность VByte (put_vbyte / get_vbyte)\n\n");
    printf("| # | Что проверяем | Число | Ожид. байт | Получено байт | Roundtrip | Итог |\n|---:|---|---:|---:|---:|---:|:---:|\n");
    int n = 0;
    for (const auto& c : VBYTE_CASES) {
        std::vector<uint8_t> bytes;
        comp::put_vbyte(bytes, c.value);
        size_t pos = 0;
        uint32_t back = comp::get_vbyte(bytes.data(), pos);
        bool ok = bytes.size() == c.expected_bytes && back == c.value && pos == bytes.size();
        printf("| %d | %s | %u | %zu | %zu | %s | %s |\n", ++n, c.what.c_str(), c.value, c.expected_bytes,
               bytes.size(), back == c.value ? "да" : "нет", mark(ok));
    }
}

// -----------------------------------------------------------------------------
// Тест 2: правильность d-gaps (encode_postings / decode_postings)
// -----------------------------------------------------------------------------
struct PostingsCase {
    std::string what;
    std::vector<int> list;
};


std::string join(const std::vector<int>& v) {
    std::string out;
    for (size_t i = 0; i < v.size(); ++i) {
        if (i == 8 && v.size() > 10) { out += ", ..., " + std::to_string(v.back()); break; }
        out += (out.empty() ? "" : ", ") + std::to_string(v[i]);
    }
    return "[" + out + "]";
}

void test_postings(const std::vector<Doc>& corpus) {
    BoolIndex index = BoolIndex::build(corpus);
    std::vector<PostingsCase> cases = {{"пустой список отсутствующего термина", {}}};
    // Отбираем неизменённые списки индекса по свойствам исходных тестов.
    const std::vector<std::pair<std::string, std::function<bool(const std::vector<int>&)>>> selectors = {
        {"один документ, ноль", [](const auto& v) { return v.size() == 1 && v[0] == 0; }},
        {"один документ, не ноль", [](const auto& v) { return v.size() == 1 && v[0] > 0; }},
        {"подряд идущие номера", [](const auto& v) { return v.size() >= 3 && v.back() - v.front() == int(v.size()) - 1; }},
        {"большие промежутки", [](const auto& v) { return v.size() >= 2 && std::adjacent_find(v.begin(), v.end(), [](int a, int b) { return b-a >= 128; }) != v.end(); }},
        {"начинается не с нуля", [](const auto& v) { return v.size() >= 2 && v[0] > 0; }},
        {"смешанные промежутки", [](const auto& v) { return v.size() >= 3 && std::adjacent_find(v.begin(), v.end(), [](int a, int b) { return b-a == 1; }) != v.end() && std::adjacent_find(v.begin(), v.end(), [](int a, int b) { return b-a >= 128; }) != v.end(); }},
    };
    for (const auto& selector : selectors) {
        const auto& label = selector.first;
        const auto& predicate = selector.second;
        auto it = std::find_if(index.terms.begin(), index.terms.end(), [&](const auto& entry) { return predicate(entry.second); });
        if (it == index.terms.end()) throw std::runtime_error("нет реального списка: " + label);
        cases.push_back({label + " (" + tok::encode(it->first) + ")", it->second});
    }
    printf("\n## Тест 2: правильность d-gaps (encode_postings / decode_postings)\n\n");
    printf("| # | Что проверяем | Список | Байт | Получено после decode | Итог |\n|---:|---|---|---:|---|:---:|\n");
    int n = 0;
    for (const auto& c : cases) {
        auto bytes = comp::encode_postings(c.list);
        auto back = comp::decode_postings(bytes.data(), bytes.size(), c.list.size());
        bool ok = back == c.list;
        printf("| %d | %s | %s | %zu | %s | %s |\n", ++n, c.what.c_str(), join(c.list).c_str(), bytes.size(),
               join(back).c_str(), mark(ok));
    }
}

// -----------------------------------------------------------------------------
// Тест 3: сжатый индекс после save_compressed + load_compressed совпадает с
// исходным (словарь, списки документов, id и заголовки) — как тест 2 в ДЗ4,
// но дополнительно проверяет, что сжатие не теряет данные.
// -----------------------------------------------------------------------------
void test_save_load(const std::vector<Doc>& corpus) {
    printf("\n## Тест 3: запись и чтение сжатого индекса (save_compressed + load_compressed)\n\n");
    printf("| Что проверяем | Итог |\n|---|:---:|\n");
    BoolIndex index = BoolIndex::build(corpus);
    std::string path = (fs::temp_directory_path() / "compressed_index_test.bin").string();
    save_compressed(index, path);
    BoolIndex loaded = load_compressed(path);
    bool same = loaded.terms == index.terms && loaded.doc_ids == index.doc_ids && loaded.titles == index.titles;
    printf("| распакованный индекс совпадает с исходным (%zu терминов) | %s |\n", index.terms.size(), mark(same));
    fs::remove(path);
}

// -----------------------------------------------------------------------------
// Тест 4: поиск по сжатому индексу (BoolIndex::search после load_compressed)
// даёт тот же результат, что и поиск по обычному (несжатому) индексу ДЗ4 —
// одни и те же запросы из ДЗ4, подтверждает, что сжатие прозрачно для поиска.
// -----------------------------------------------------------------------------
const std::vector<std::string> SEARCH_QUERIES = {
    "акула",
    "акула && !гигантская",
    "сом || окунь",
    "(акула || сом) && !амур",
    "рыба && (река || озеро) && !хищник",
    "нерест икра",
    "!рыба",
    "кит",
    "трактор",
};

void test_search(const std::vector<Doc>& corpus) {
    printf("\n## Тест 4: поиск по сжатому индексу совпадает с поиском ДЗ4\n\n");
    printf("| # | Запрос | Несжатый | Сжатый | Итог |\n|---:|---|---:|---:|:---:|\n");
    BoolIndex plain = BoolIndex::build(corpus);
    std::string path = (fs::temp_directory_path() / "compressed_index_search.bin").string();
    save_compressed(plain, path);
    BoolIndex compressed = load_compressed(path);
    int n = 0;
    for (const auto& q : SEARCH_QUERIES) {
        auto a = plain.search(q), b = compressed.search(q);
        bool ok = a == b;
        printf("| %d | `%s` | %zu док. | %zu док. | %s |\n", ++n, q.c_str(), a.size(), b.size(), mark(ok));
    }
    fs::remove(path);
}

// -----------------------------------------------------------------------------
// Тест 5: степень сжатия не хуже порога (регрессия) на полном корпусе.
// Словарь (термины, id, заголовки) хранится в обоих форматах одинаково,
// поэтому доля считается от всего файла, а не только от списков документов.
// -----------------------------------------------------------------------------
const double MAX_COMPRESSED_RATIO = 0.6;

void test_compression_ratio(const std::vector<Doc>& corpus) {
    printf("\n## Тест 5: степень сжатия не хуже порога\n\n");
    printf("Порог: сжатый индекс полного корпуса не больше %.0f%% от несжатого (формат ДЗ4).\n\n",
           MAX_COMPRESSED_RATIO * 100);
    printf("| Несжатый, байт | Сжатый, байт | Доля | Итог |\n|---:|---:|---:|:---:|\n");
    BoolIndex index = BoolIndex::build(corpus);
    std::string unpath = (fs::temp_directory_path() / "ratio_uncompressed.bin").string();
    std::string cpath = (fs::temp_directory_path() / "ratio_compressed.bin").string();
    index.save(unpath);
    save_compressed(index, cpath);
    size_t un = fs::file_size(unpath), c = fs::file_size(cpath);
    double ratio = double(c) / un;
    printf("| %zu | %zu | %.1f%% | %s |\n", un, c, ratio * 100, mark(ratio <= MAX_COMPRESSED_RATIO));
    fs::remove(unpath);
    fs::remove(cpath);
}

// -----------------------------------------------------------------------------
// Тест 6: скорость сохранения и загрузки сжатого индекса — тексты уже
// проиндексированы, измеряется только save_compressed / load_compressed на
// 1/16, 1/4 и всём корпусе. Порог ниже, чем для несжатого формата (ДЗ4), потому
// что VByte требует побайтовой обработки.
// -----------------------------------------------------------------------------
const double MIN_SAVE_LOAD_MB_PER_S = 5;
const std::vector<int> PARTS = {16, 4, 1};

void bench_save_load(const std::vector<Doc>& corpus) {
    printf("\n## Тест 6: скорость сохранения и загрузки сжатого индекса\n\n");
    printf("Порог: не меньше %.0f MB/с (от размера сжатого файла) и на запись, и на чтение.\n\n",
           MIN_SAVE_LOAD_MB_PER_S);
    printf("| # | Корпус | Размер сжатого, KB | Запись, мс | Чтение, мс | Запись, MB/с | Чтение, MB/с | Итог |\n");
    printf("|---:|---|---:|---:|---:|---:|---:|:---:|\n");
    std::string path = (fs::temp_directory_path() / "compressed_bench.bin").string();
    int n = 0;
    for (int part : PARTS) {
        BoolIndex index = BoolIndex::build(part_of(corpus, part));
        double t_save = best_time([&] { save_compressed(index, path); });
        size_t terms = 0;
        double t_load = best_time([&] { terms = load_compressed(path).terms.size(); });
        double mb = fs::file_size(path) / 1024.0 / 1024;
        bool ok = mb / t_save >= MIN_SAVE_LOAD_MB_PER_S && mb / t_load >= MIN_SAVE_LOAD_MB_PER_S &&
                  terms == index.terms.size();
        printf("| %d | %s | %.0f | %.2f | %.2f | %.1f | %.1f | %s |\n", ++n, part_name(part).c_str(), mb * 1024, t_save * 1000,
               t_load * 1000, mb / t_save, mb / t_load, mark(ok));
    }
    fs::remove(path);
}

int main() {
    test_vbyte();
    auto corpus = load_docs(DOCS_DIR);
    if (corpus.empty()) throw std::runtime_error("пустой корпус");
    printf("\nКорпус: %zu реальных документов.\n", corpus.size());
    test_postings(corpus);
    test_save_load(corpus);
    test_search(corpus);
    test_compression_ratio(corpus);
    bench_save_load(corpus);

    printf("\nПройдено: %d из %d\n", total - failed, total);
    return failed ? 1 : 0;
}
