// Тесты булева индекса и булева поиска.
// Тест 1: правильность поиска
// Тест 2: запись и чтение индекса
// Тест 3: скорость построения индекса
// Тест 4: скорость записи и чтения индекса
// Тест 5: скорость операций И / ИЛИ / НЕ
// Тест 6: скорость поиска
// Тесты 1–2 работают на полном корпусе из ДЗ1. Ожидаемый ответ теста 1 считается
// без индекса — прямым перебором документов. Тесты скорости измеряют время на
// 1/16, 1/4 и всём корпусе и сравнивают скорость с порогом.
// Запуск: ./tests  (код возврата 1, если хотя бы один тест не прошёл)
#include <chrono>
#include <cstdio>
#include <set>

#include "bool_index.hpp"

// -----------------------------------------------------------------------------
// Данные для теста 1 (правильность поиска): запрос и то же условие на C++.
// has("слово") — есть ли слово (в любой форме) в проверяемом документе.
// -----------------------------------------------------------------------------
using Has = std::function<bool(const std::string&)>;

struct SearchCase {
    std::string what, query;
    std::function<bool(const Has&)> expected;  // пусто — запрос должен считаться ошибочным
};

const std::vector<SearchCase> SEARCH_CASES = {
    {"одно слово", "акула", [](const Has& has) { return has("акула"); }},
    {"другая словоформа", "акулы", [](const Has& has) { return has("акула"); }},
    {"И", "акула && гигантская", [](const Has& has) { return has("акула") && has("гигантская"); }},
    {"пробел = И", "акула гигантская", [](const Has& has) { return has("акула") && has("гигантская"); }},
    {"ИЛИ", "сом || окунь", [](const Has& has) { return has("сом") || has("окунь"); }},
    {"НЕ", "!акула", [](const Has& has) { return !has("акула"); }},
    {"И + НЕ", "реки && !сом", [](const Has& has) { return has("река") && !has("сом"); }},
    {"&& важнее ||", "акула || сом && амур", [](const Has& has) { return has("акула") || (has("сом") && has("амур")); }},
    {"скобки", "(акула || сом) && амур", [](const Has& has) { return (has("акула") || has("сом")) && has("амур"); }},
    {"двойное НЕ", "!!акула", [](const Has& has) { return has("акула"); }},
    {"сложный запрос", "рыба && (река || озеро) && !хищник",
     [](const Has& has) { return has("рыба") && (has("река") || has("озеро")) && !has("хищник"); }},
    {"НЕ от частого слова", "!рыба", [](const Has& has) { return !has("рыба"); }},
    {"нет в индексе", "трактор", [](const Has&) { return false; }},
    {"НЕ от отсутствующего", "!трактор", [](const Has&) { return true; }},
    {"не закрыта скобка", "(акула || сом", nullptr},
    {"лишняя скобка", "акула)", nullptr},
    {"нет второго операнда", "акула &&", nullptr},
    {"пустой запрос", "", nullptr},
};
// -----------------------------------------------------------------------------

// -----------------------------------------------------------------------------
// Настройки для тестов 3–6 (скорость): пороги и размеры данных.
// Пороги взяты с большим запасом, чтобы тесты проходили на любом обычном
// компьютере и падали только при серьёзном замедлении.
// -----------------------------------------------------------------------------
const double MIN_BUILD_MB_PER_S = 2;
const double MIN_SAVE_LOAD_MB_PER_S = 20;
const double MIN_OPS_MLN_PER_S = 100;
const double MIN_SEARCH_THOUSAND_PER_S = 20;
// Доли корпуса: каждый 16-й, каждый 4-й и все документы.
const std::vector<int> PARTS = {16, 4, 1};
const std::vector<int> LIST_SIZES = {100'000, 1'000'000, 10'000'000};
const int SEARCH_REPEATS = 100;

const std::vector<std::string> BENCH_QUERIES = {
    "акула",
    "акула && !гигантская",
    "сом || окунь",
    "(акула || сом) && !амур",
    "рыба && (река || озеро) && !хищник",
    "нерест икра",
    "!рыба",
    "кит",
};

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
// -----------------------------------------------------------------------------

int failed = 0, total = 0;

// Учитывает результат теста и возвращает отметку для таблицы.
const char* mark(bool ok) {
    ++total, failed += !ok;
    return ok ? "✅" : "❌";
}

// Каждый part-й документ корпуса (part = 1 — весь корпус).
std::vector<Doc> part_of(const std::vector<Doc>& docs, int part) {
    std::vector<Doc> out;
    for (size_t i = 0; i < docs.size(); i += part) out.push_back(docs[i]);
    return out;
}

std::string part_name(int part) { return part == 1 ? "весь" : "1/" + std::to_string(part); }

// Документы, подходящие под условие, — перебором всех документов без индекса.
// doc_stems — основы слов каждого документа, выделенные заранее.
PostingList brute_force(const std::vector<std::set<std::u32string>>& doc_stems,
                        const std::function<bool(const Has&)>& expected) {
    PostingList out;
    for (int d = 0; d < int(doc_stems.size()); ++d) {
        Has has = [&](const std::string& word) { return doc_stems[d].count(tok::stem(tok::decode(word))) > 0; };
        if (expected(has)) out.push_back(d);
    }
    return out;
}

// -----------------------------------------------------------------------------
// Тест 1: правильность поиска
// Для каждого запроса один вызов BoolIndex::search по индексу полного корпуса;
// результат сравнивается с прямым перебором документов.
// -----------------------------------------------------------------------------
void test_search(const std::vector<Doc>& corpus) {
    printf("## Тест 1: правильность поиска (BoolIndex::search)\n\n");
    printf("Корпус: %zu документов. Ожидаемый ответ — прямой перебор документов без индекса.\n\n", corpus.size());
    printf("| # | Что проверяем | Запрос | Ожидается | Получено | Итог |\n|---:|---|---|---|---|:---:|\n");
    BoolIndex index = BoolIndex::build(corpus);
    std::vector<std::set<std::u32string>> doc_stems(corpus.size());
    for (size_t d = 0; d < corpus.size(); ++d)
        for (const auto& token : tok::tokenize(corpus[d].text)) doc_stems[d].insert(tok::stem(token));
    int n = 0;
    for (const auto& c : SEARCH_CASES) {
        PostingList expected = c.expected ? brute_force(doc_stems, c.expected) : PostingList{};
        std::string got;
        bool ok;
        try {
            PostingList found = index.search(c.query);
            got = std::to_string(found.size()) + " док.";
            ok = c.expected && found == expected;
        } catch (const std::exception& e) {
            got = std::string("ошибка: ") + e.what();
            ok = !c.expected;
        }
        std::string query = c.query.empty() ? "(пусто)" : "`" + c.query + "`";
        std::string want = c.expected ? std::to_string(expected.size()) + " док." : "ошибка";
        printf("| %d | %s | %s | %s | %s | %s |\n", ++n, c.what.c_str(), query.c_str(), want.c_str(), got.c_str(),
               mark(ok));
    }
}

// -----------------------------------------------------------------------------
// Тест 2: запись и чтение индекса
// Индекс полного корпуса после BoolIndex::save и BoolIndex::load должен совпасть с исходным.
// -----------------------------------------------------------------------------
void test_save_load(const std::vector<Doc>& corpus) {
    printf("\n## Тест 2: запись и чтение индекса (BoolIndex::save + BoolIndex::load)\n\n");
    printf("| Что проверяем | Итог |\n|---|:---:|\n");
    BoolIndex index = BoolIndex::build(corpus);
    std::string path = (fs::temp_directory_path() / "bool_index_test.bin").string();
    index.save(path);
    BoolIndex loaded = BoolIndex::load(path);
    bool same = loaded.terms == index.terms && loaded.doc_ids == index.doc_ids && loaded.titles == index.titles;
    printf("| загруженный индекс совпадает с исходным (%zu терминов) | %s |\n", index.terms.size(), mark(same));
}

// -----------------------------------------------------------------------------
// Тест 3: скорость построения индекса
// Один вызов BoolIndex::build на 1/16, 1/4 и весь корпус (тексты уже прочитаны с диска);
// скорость должна быть не ниже MIN_BUILD_MB_PER_S.
// -----------------------------------------------------------------------------
void bench_build(const std::vector<Doc>& corpus) {
    printf("\n## Тест 3: скорость построения индекса (BoolIndex::build)\n\n");
    printf("Порог: не меньше %.0f MB/с текста. Время — лучшее из 3 запусков.\n\n", MIN_BUILD_MB_PER_S);
    printf("| # | Корпус | Документов | Объём, KB | Терминов | Время, мс | мс на KB | MB/с | Итог |\n");
    printf("|---:|---|---:|---:|---:|---:|---:|---:|:---:|\n");
    int n = 0;
    for (int part : PARTS) {
        auto docs = part_of(corpus, part);
        size_t bytes = 0;
        for (const auto& d : docs) bytes += d.text.size();
        size_t terms = 0;
        double t = best_time([&] { terms = BoolIndex::build(docs).terms.size(); });
        double kb = bytes / 1024.0, mb_per_s = kb / 1024 / t;
        printf("| %d | %s | %zu | %.0f | %zu | %.2f | %.4f | %.1f | %s |\n", ++n, part_name(part).c_str(), docs.size(), kb, terms,
               t * 1000, t * 1000 / kb, mb_per_s, mark(mb_per_s >= MIN_BUILD_MB_PER_S));
    }
}

// -----------------------------------------------------------------------------
// Тест 4: скорость записи и чтения индекса
// BoolIndex::save и BoolIndex::load для индекса по 1/16, 1/4 и всему корпусу; обе скорости
// должны быть не ниже MIN_SAVE_LOAD_MB_PER_S.
// -----------------------------------------------------------------------------
void bench_save_load(const std::vector<Doc>& corpus) {
    printf("\n## Тест 4: скорость записи и чтения индекса (BoolIndex::save, BoolIndex::load)\n\n");
    printf("Порог: не меньше %.0f MB/с на запись и на чтение. Время — лучшее из 3 запусков.\n\n",
           MIN_SAVE_LOAD_MB_PER_S);
    printf("| # | Корпус | Размер индекса, KB | Запись, мс | Чтение, мс | Запись, MB/с | Чтение, MB/с | Итог |\n");
    printf("|---:|---|---:|---:|---:|---:|---:|:---:|\n");
    std::string path = (fs::temp_directory_path() / "bool_index_bench.bin").string();
    int n = 0;
    for (int part : PARTS) {
        BoolIndex index = BoolIndex::build(part_of(corpus, part));
        double t_save = best_time([&] { index.save(path); });
        size_t terms = 0;
        double t_load = best_time([&] { terms = BoolIndex::load(path).terms.size(); });
        double mb = fs::file_size(path) / 1024.0 / 1024;
        bool ok = mb / t_save >= MIN_SAVE_LOAD_MB_PER_S && mb / t_load >= MIN_SAVE_LOAD_MB_PER_S &&
                  terms == index.terms.size();
        printf("| %d | %s | %.0f | %.2f | %.2f | %.0f | %.0f | %s |\n", ++n, part_name(part).c_str(), mb * 1024, t_save * 1000,
               t_load * 1000, mb / t_save, mb / t_load, mark(ok));
    }
    fs::remove(path);
}

// -----------------------------------------------------------------------------
// Тест 5: скорость операций И / ИЛИ / НЕ
// intersect, unite и complement на искусственных списках: чётные номера и номера,
// кратные 3, среди N документов. Скорость в элементах входа (для НЕ — N) должна
// быть не ниже MIN_OPS_MLN_PER_S.
// -----------------------------------------------------------------------------
void bench_operations() {
    printf("\n## Тест 5: скорость операций И / ИЛИ / НЕ (intersect, unite, complement)\n\n");
    printf("Порог: не меньше %.0f млн элементов/с. Время — лучшее из 3 запусков.\n\n", MIN_OPS_MLN_PER_S);
    printf("| # | Операция | Документов N | Элементов на входе | Время, мс | нс на элемент | млн элементов/с | Итог |\n");
    printf("|---:|---|---:|---:|---:|---:|---:|:---:|\n");
    int n = 0;
    for (int docs : LIST_SIZES) {
        PostingList a, b;
        for (int d = 0; d < docs; d += 2) a.push_back(d);
        for (int d = 0; d < docs; d += 3) b.push_back(d);
        struct Op {
            const char* name;
            size_t input;
            std::function<size_t()> run;
        };
        const std::vector<Op> ops = {
            {"И", a.size() + b.size(), [&] { return intersect(a, b).size(); }},
            {"ИЛИ", a.size() + b.size(), [&] { return unite(a, b).size(); }},
            {"НЕ", size_t(docs), [&] { return complement(a, docs).size(); }},
        };
        for (const auto& op : ops) {
            size_t sink = 0;
            double t = best_time([&] { sink += op.run(); });
            double mln_per_s = op.input / t / 1e6;
            printf("| %d | %s | %d | %zu | %.2f | %.2f | %.0f | %s |\n", ++n, op.name, docs, op.input, t * 1000,
                   t * 1e9 / op.input, mln_per_s, mark(mln_per_s >= MIN_OPS_MLN_PER_S && sink > 0));
        }
    }
}

// -----------------------------------------------------------------------------
// Тест 6: скорость поиска
// BENCH_QUERIES подряд SEARCH_REPEATS раз по индексу 1/16, 1/4 и всего корпуса (индекс
// построен заранее, разбор запроса входит в замер); скорость должна быть не ниже
// MIN_SEARCH_THOUSAND_PER_S.
// -----------------------------------------------------------------------------
void bench_search(const std::vector<Doc>& corpus) {
    printf("\n## Тест 6: скорость поиска (BoolIndex::search)\n\n");
    printf("Порог: не меньше %.0f тыс. запросов/с. %zu запросов × %d повторов, время — лучшее из 3 запусков.\n\n",
           MIN_SEARCH_THOUSAND_PER_S, BENCH_QUERIES.size(), SEARCH_REPEATS);
    printf("| # | Корпус | Документов | Найдено за проход | Время, мс | мкс на запрос | тыс. запросов/с | Итог |\n");
    printf("|---:|---|---:|---:|---:|---:|---:|:---:|\n");
    int n = 0;
    for (int part : PARTS) {
        BoolIndex index = BoolIndex::build(part_of(corpus, part));
        size_t found = 0;
        double t = best_time([&] {
            found = 0;
            for (int r = 0; r < SEARCH_REPEATS; ++r)
                for (const auto& q : BENCH_QUERIES) found += index.search(q).size();
        });
        size_t queries = BENCH_QUERIES.size() * SEARCH_REPEATS;
        double thousand_per_s = queries / t / 1000;
        printf("| %d | %s | %zu | %zu | %.2f | %.2f | %.0f | %s |\n", ++n, part_name(part).c_str(), index.doc_ids.size(),
               found / SEARCH_REPEATS, t * 1000, t * 1e6 / queries, thousand_per_s,
               mark(thousand_per_s >= MIN_SEARCH_THOUSAND_PER_S));
    }
}

int main() {
    auto corpus = load_docs(DOCS_DIR);
    test_search(corpus);
    test_save_load(corpus);
    bench_build(corpus);
    bench_save_load(corpus);
    bench_operations();
    bench_search(corpus);

    printf("\nПройдено: %d из %d\n", total - failed, total);
    return failed ? 1 : 0;
}
