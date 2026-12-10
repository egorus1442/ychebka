// Качество ранжирования: булев поиск ДЗ4 (без ранжирования), TF-IDF из ДЗ3
// (без нормировки) и TF-IDF с косинусной нормировкой (ДЗ7), каждый в трёх режимах.
// Метрики P@5, P@10, MAP, DCG@10, NDCG@10, ERR@10.
// Запуск: ./evaluate
#include <cstdio>

#include "../hw3/index.hpp"
#include "../hw4/bool_index.hpp"
#include "../hw6/metrics.hpp"

struct Method {
    const char* name;
    std::function<std::vector<int>(const std::string&)> search;
};

int main() {
    auto docs = load_docs(DOCS_DIR);
    Index raw(docs, Weighting::Raw);
    Index ranked(docs, Weighting::Cosine);
    BoolIndex boolean = BoolIndex::build(docs);

    // Булевы И / ИЛИ по словам запроса: выдача в порядке номеров документов.
    // ИЛИ находит то же множество, что TF-IDF, И — только документы со всеми словами.
    auto bool_op = [&](const char* op) {
        return [&boolean, op](const std::string& q) {
            std::string expr;
            for (const auto& t : tok::tokenize(q)) expr += (expr.empty() ? "" : op) + tok::encode(t);
            return boolean.search(expr);
        };
    };
    const std::vector<Method> methods = {
        {"булев ИЛИ (ДЗ4)", bool_op(" || ")},
        {"булев И (ДЗ4)", bool_op(" && ")},
        {"TF-IDF exact (ДЗ3)", [&](const std::string& q) { return raw.search(q, Mode::Exact); }},
        {"TF-IDF stem (ДЗ3)", [&](const std::string& q) { return raw.search(q, Mode::Stem); }},
        {"TF-IDF bonus (ДЗ3)", [&](const std::string& q) { return raw.search(q, Mode::Bonus); }},
        {"TF-IDF exact, косинус", [&](const std::string& q) { return ranked.search(q, Mode::Exact); }},
        {"TF-IDF stem, косинус", [&](const std::string& q) { return ranked.search(q, Mode::Stem); }},
        {"TF-IDF bonus, косинус", [&](const std::string& q) { return ranked.search(q, Mode::Bonus); }},
    };

    std::vector<metrics::Scores> total(methods.size());
    printf("## NDCG@10 по запросам\n\n| Запрос |");
    for (const auto& m : methods) printf(" %s |", m.name);
    printf("\n|---|");
    for (size_t i = 0; i < methods.size(); ++i) printf("---:|");
    printf("\n");
    for (const auto& [query, relevant] : metrics::queries()) {
        printf("| %s |", query.c_str());
        for (size_t m = 0; m < methods.size(); ++m) {
            std::vector<std::string> found;
            for (int d : methods[m].search(query)) found.push_back(docs[d].id);
            auto s = metrics::evaluate(found, {relevant.begin(), relevant.end()});
            total[m] += s;
            printf(" %.3f |", s.ndcg);
        }
        printf("\n");
    }

    printf("\n## Средние метрики (%zu запросов, K = %zu)\n\n", metrics::queries().size(), metrics::K);
    printf("| Метод | P@5 | P@10 | MAP | DCG@10 | NDCG@10 | ERR@10 |\n|---|---:|---:|---:|---:|---:|---:|\n");
    for (size_t m = 0; m < methods.size(); ++m) {
        auto s = total[m] / metrics::queries().size();
        printf("| %s | %.3f | %.3f | %.3f | %.3f | %.3f | %.3f |\n", methods[m].name, s.p5, s.p10, s.ap, s.dcg, s.ndcg,
               s.err);
    }
}
