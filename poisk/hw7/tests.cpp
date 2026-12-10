// Тесты TF-IDF ранжирования.
// Тест 1: правильность ранжирования (Index::search) на реальном корпусе с
//         независимым прямым подсчётом весов
// Тест 2: формулы метрик качества AP, DCG, NDCG, ERR (metrics::evaluate)
// Тест 3: скорость построения индекса (Index::Index)
// Тест 4: скорость поиска (Index::search)
// Запуск: ./tests  (код возврата 1, если хотя бы один тест не прошёл)
#include <chrono>
#include <cstdio>
#include <set>
#include <string>
#include <vector>

#include "../hw3/index.hpp"
#include "../hw6/metrics.hpp"

int failed = 0, total = 0;

const char* mark(bool ok) {
    ++total, failed += !ok;
    return ok ? "✅" : "❌";
}

std::string join(const std::vector<int>& ids) {
    std::string out;
    for (int d : ids) out += (out.empty() ? "" : ", ") + std::to_string(d);
    return "[" + out + "]";
}

// Независимый эталон: прямой подсчёт частот в каждом реальном документе,
// без Index и его списков. Используются те же токенизация и формула весов.
struct Reference {
    std::vector<std::unordered_map<std::u32string, int>> tf;
    std::unordered_map<std::u32string, size_t> df;
    std::vector<double> lengths;

    explicit Reference(const std::vector<Doc>& docs) {
        for (const auto& doc : docs) {
            std::unordered_map<std::u32string, int> counts;
            for (const auto& t : tok::tokenize(doc.text)) ++counts[t];
            double square = 0;
            for (const auto& [term, count] : counts) {
                ++df[term];
                square += std::pow(1 + std::log(count), 2);
            }
            tf.push_back(std::move(counts));
            lengths.push_back(std::sqrt(square));
        }
    }

    std::vector<int> search(const std::string& query, bool cosine = false, size_t top = 10) const {
        auto terms = tok::tokenize(query);
        std::vector<std::pair<double, int>> scored;
        for (size_t d = 0; d < tf.size(); ++d) {
            double score = 0;
            for (const auto& term : terms) {
                auto it = tf[d].find(term);
                if (it != tf[d].end()) score += (1 + std::log(it->second)) * std::log(double(tf.size()) / df.at(term));
            }
            if (cosine && lengths[d] > 0) score /= lengths[d];
            if (score > 0) scored.push_back({score, int(d)});
        }
        std::stable_sort(scored.begin(), scored.end(), [](auto a, auto b) { return a.first > b.first; });
        std::vector<int> ids;
        for (size_t i = 0; i < std::min(top, scored.size()); ++i) ids.push_back(scored[i].second);
        return ids;
    }
};

void test_ranking(const std::vector<Doc>& docs, const Index& raw, const Index& cosine, const Reference& ref) {
    printf("## Тест 1: правильность ранжирования (Index::search, формула TF-IDF)\n\n");
    printf("Реальный корпус: %zu документов. Ожидания — прямой подсчёт TF/DF по текстам.\n\n", docs.size());
    printf("| # | Что проверяем | Запрос | Ожидаемый порядок | Получено | Итог |\n|---:|---|---|---|---|:---:|\n");
    std::string absent = "несуществующийтермин";
    while (ref.df.count(tok::decode(absent))) absent += "а";
    std::string rare;
    size_t rare_df = docs.size();
    for (const auto& token : tok::tokenize("латимерия целакант стерлядь протоптер мегалодон")) {
        auto it = ref.df.find(token);
        if (it != ref.df.end() && it->second < rare_df) rare = tok::encode(token), rare_df = it->second;
    }
    if (rare.empty()) throw std::runtime_error("в корпусе нет термина для проверки IDF");
    struct Case { const char* what; std::string query; size_t top; bool normalized; };
    const std::vector<Case> cases = {
        {"одно слово, разная частота", "акула", 10, false},
        {"другое слово", "скат", 10, false},
        {"сумма весов по двум словам", "акула скат", 10, false},
        {"idf редкого слова", rare, 10, false},
        {"слова нет в корпусе", absent, 10, false},
        {"top=1 обрезает список", "акула скат", 1, false},
        {"без нормировки: веса реальных статей", "акула", 10, false},
        {"косинусная нормировка реальных статей", "акула", 10, true},
    };
    int n = 0;
    for (const auto& c : cases) {
        auto expected = ref.search(c.query, c.normalized, c.top);
        auto got = (c.normalized ? cosine : raw).search(c.query, Mode::Exact, c.top);
        printf("| %d | %s | `%s` | %s | %s | %s |\n", ++n, c.what, c.query.c_str(),
               join(expected).c_str(), join(got).c_str(), mark(got == expected));
    }
}

// Эталон метрик через позиции релевантных документов. Вход — неизменённая
// выдача по реальному запросу (или её префикс), разметка — qrels.tsv.
metrics::Scores reference_metrics(const std::vector<std::string>& found, const std::set<std::string>& rel) {
    metrics::Scores s;
    std::vector<size_t> positions;
    for (const auto& id : rel) {
        auto end = found.begin() + std::min(found.size(), metrics::K);
        auto it = std::find(found.begin(), end, id);
        if (it != end) positions.push_back(std::distance(found.begin(), it) + 1);
    }
    std::sort(positions.begin(), positions.end());
    for (size_t j = 0; j < positions.size(); ++j) {
        double rank = positions[j];
        s.p5 += rank <= 5 ? 0.2 : 0;
        s.p10 += 0.1;
        s.ap += double(j + 1) / rank / std::min(rel.size(), metrics::K);
        s.dcg += 1 / std::log2(rank + 1);
        s.err += std::pow(0.5, j + 1) / rank;
    }
    double ideal = 0;
    for (size_t i = 1; i <= std::min(rel.size(), metrics::K); ++i) ideal += 1 / std::log2(i + 1);
    s.ndcg = ideal ? s.dcg / ideal : 0;
    return s;
}

void test_metrics(const std::vector<Doc>& docs, const Index& raw, const Index& cosine) {
    printf("\n## Тест 2: формулы метрик качества (metrics::evaluate)\n\n");
    printf("| # | Что проверяем | AP | DCG@10 | NDCG@10 | ERR@10 | Итог |\n|---:|---|---:|---:|---:|---:|:---:|\n");
    struct Case { std::string query; std::vector<std::string> found; std::set<std::string> relevant; };
    std::vector<Case> cases(4);
    for (const auto& [query, relevant] : metrics::queries()) {
        std::set<std::string> rel(relevant.begin(), relevant.end());
        if (rel.empty()) throw std::runtime_error("пустая разметка: " + query);
        for (const Index* index : {&raw, &cosine}) {
            std::vector<std::string> found;
            for (int d : index->search(query, Mode::Exact)) found.push_back(docs[d].id);
            auto expected = reference_metrics(found, rel);
            if (cases[0].query.empty() && expected.ap > 0 && expected.ap < 1) cases[0] = {query, found, rel};
            if (cases[1].query.empty() && std::abs(expected.ap - 1) < 1e-9) cases[1] = {query, found, rel};
            if (cases[3].query.empty() && !found.empty() && expected.ap == 0) cases[3] = {query, found, rel};
            auto first = std::find_if(found.begin(), found.end(), [&](const auto& id) { return rel.count(id); });
            if (cases[2].query.empty() && first != found.begin() && first != found.end()) {
                found.erase(first + 1, found.end()); // Реальный префикс: первый релевантный в конце.
                cases[2] = {query, found, rel};
            }
        }
    }
    const std::vector<std::string> labels = {"частичное совпадение, один релевантный не найден", "идеальный порядок",
        "релевантный документ в конце выдачи", "ничего релевантного не найдено"};
    auto near = [](double a, double b) { return std::abs(a - b) < 1e-9; };
    for (size_t i = 0; i < cases.size(); ++i) {
        const auto& c = cases[i];
        if (c.query.empty()) throw std::runtime_error("не найден реальный пример: " + labels[i]);
        auto expected = reference_metrics(c.found, c.relevant);
        auto got = metrics::evaluate(c.found, c.relevant);
        bool ok = near(got.p5, expected.p5) && near(got.p10, expected.p10) && near(got.ap, expected.ap) &&
            near(got.dcg, expected.dcg) && near(got.ndcg, expected.ndcg) && near(got.err, expected.err);
        printf("| %zu | %s (%s) | %.4f | %.4f | %.4f | %.4f | %s |\n", i + 1,
               labels[i].c_str(), c.query.c_str(), got.ap, got.dcg, got.ndcg, got.err, mark(ok));
    }
}

// -----------------------------------------------------------------------------
// Настройки для тестов 3 и 4 (скорость): пороги и размеры корпуса.
// -----------------------------------------------------------------------------
const double MIN_BUILD_MB_PER_S = 2;
const double MIN_SEARCH_THOUSAND_PER_S = 1;
// Доли корпуса: каждый 16-й, каждый 4-й и все документы.
const std::vector<int> PARTS = {16, 4, 1};
const std::vector<std::string> BENCH_QUERIES = {
    "акула", "чем питается окунь", "рыбы Байкала", "аквариумные рыбки", "сиговые",
};
const int SEARCH_REPEATS = 50;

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
// Тест 3: скорость построения индекса (Index::Index) — токенизация, стемминг,
// заполнение словоформенного и основного индексов. Порог: не меньше 2 MB/с текста.
// -----------------------------------------------------------------------------
void bench_build(const std::vector<Doc>& corpus) {
    printf("\n## Тест 3: скорость построения индекса (Index::Index)\n\n");
    printf("Порог: не меньше %.0f MB/с текста. Время — лучшее из 3 запусков.\n\n", MIN_BUILD_MB_PER_S);
    printf("| # | Корпус | Документов | Объём, KB | Время, мс | MB/с | Итог |\n|---:|---|---:|---:|---:|---:|:---:|\n");
    int n = 0;
    for (int part : PARTS) {
        auto docs = part_of(corpus, part);
        size_t bytes = 0;
        for (const auto& d : docs) bytes += d.text.size();
        double t = best_time([&] { Index index(docs, Weighting::Cosine); });
        double kb = bytes / 1024.0, mb_per_s = kb / 1024 / t;
        printf("| %d | %s | %zu | %.0f | %.2f | %.1f | %s |\n", ++n, part_name(part).c_str(), docs.size(), kb, t * 1000, mb_per_s,
               mark(mb_per_s >= MIN_BUILD_MB_PER_S));
    }
}

// -----------------------------------------------------------------------------
// Тест 4: скорость поиска (Index::search) — несколько запросов подряд
// SEARCH_REPEATS раз, индекс построен заранее. Порог: не меньше 1 тыс. запросов/с.
// -----------------------------------------------------------------------------
void bench_search(const std::vector<Doc>& corpus) {
    printf("\n## Тест 4: скорость поиска (Index::search)\n\n");
    printf("Порог: не меньше %.0f тыс. запросов/с. Время — лучшее из 3 запусков.\n\n", MIN_SEARCH_THOUSAND_PER_S);
    printf("| # | Корпус | Документов | Время, мс | тыс. запросов/с | Итог |\n|---:|---|---:|---:|---:|:---:|\n");
    int n = 0;
    for (int part : PARTS) {
        auto docs = part_of(corpus, part);
        Index index(docs, Weighting::Cosine);
        size_t found = 0;
        double t = best_time([&] {
            found = 0;
            for (int r = 0; r < SEARCH_REPEATS; ++r)
                for (const auto& q : BENCH_QUERIES) found += index.search(q, Mode::Bonus, 10).size();
        });
        size_t queries = BENCH_QUERIES.size() * SEARCH_REPEATS;
        double thousand_per_s = queries / t / 1000;
        printf("| %d | %s | %zu | %.2f | %.2f | %s |\n", ++n, part_name(part).c_str(), docs.size(), t * 1000, thousand_per_s,
               mark(thousand_per_s >= MIN_SEARCH_THOUSAND_PER_S));
        (void)found;
    }
}

int main() {
    auto corpus = load_docs(DOCS_DIR);
    if (corpus.empty() || metrics::queries().empty()) throw std::runtime_error("нет корпуса или разметки");
    std::set<std::string> ids;
    for (const auto& doc : corpus) ids.insert(doc.id);
    for (const auto& [query, relevant] : metrics::queries())
        for (const auto& id : relevant)
            if (!ids.count(id)) throw std::runtime_error("разметка ссылается на отсутствующий документ: " + id);
    {
        Reference ref(corpus);
        Index raw(corpus, Weighting::Raw), cosine(corpus, Weighting::Cosine);
        test_ranking(corpus, raw, cosine, ref);
        test_metrics(corpus, raw, cosine);
    }
    bench_build(corpus);
    bench_search(corpus);

    printf("\nПройдено: %d из %d\n", total - failed, total);
    return failed ? 1 : 0;
}
