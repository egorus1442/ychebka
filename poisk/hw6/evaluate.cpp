// Качество булева поиска до и после сжатия индекса (P@5, P@10, MAP, DCG, NDCG, ERR).
// Сжатие без потерь, поэтому метрики должны совпасть; программа это проверяет.
// Запуск: ./evaluate  (код возврата 1, если метрики разошлись)
#include <cstdio>

#include "compressed_index.hpp"
#include "metrics.hpp"

// Слова запроса через && (И) или || (ИЛИ); выдача — номера документов по возрастанию.
std::string bool_query(const std::string& query, const char* op) {
    std::string out;
    for (const auto& t : tok::tokenize(query)) out += (out.empty() ? "" : op) + tok::encode(t);
    return out;
}

metrics::Scores run(const BoolIndex& index, const char* op) {
    metrics::Scores sum;
    for (const auto& [query, relevant] : metrics::queries()) {
        std::vector<std::string> found;
        for (int d : index.search(bool_query(query, op))) found.push_back(index.doc_ids[d]);
        sum += metrics::evaluate(found, {relevant.begin(), relevant.end()});
    }
    return sum / metrics::queries().size();
}

int main() {
    BoolIndex built = BoolIndex::build(load_docs(DOCS_DIR));
    std::string plain_path = (fs::temp_directory_path() / "eval_plain.bin").string();
    std::string comp_path = (fs::temp_directory_path() / "eval_compressed.bin").string();
    built.save(plain_path);
    save_compressed(built, comp_path);
    BoolIndex plain = BoolIndex::load(plain_path), compressed = load_compressed(comp_path);

    printf("## Качество булева поиска до и после сжатия (%zu запросов, K = %zu)\n\n", metrics::queries().size(),
           metrics::K);
    printf("| Индекс | Оператор | P@5 | P@10 | MAP | DCG@10 | NDCG@10 | ERR@10 |\n|---|---|---:|---:|---:|---:|---:|---:|\n");
    bool same = true;
    for (const char* op : {" && ", " || "}) {
        auto a = run(plain, op), b = run(compressed, op);
        const char* name = op[1] == '&' ? "И" : "ИЛИ";
        for (auto [label, s] : {std::pair{"несжатый (ДЗ4)", a}, std::pair{"сжатый (ДЗ6)", b}})
            printf("| %s | %s | %.3f | %.3f | %.3f | %.3f | %.3f | %.3f |\n", label, name, s.p5, s.p10, s.ap, s.dcg,
                   s.ndcg, s.err);
        same = same && a.p5 == b.p5 && a.p10 == b.p10 && a.dcg == b.dcg && a.ap == b.ap && a.ndcg == b.ndcg && a.err == b.err;
    }
    printf("\nМетрики совпадают: %s\n", same ? "да" : "НЕТ");
    fs::remove(plain_path);
    fs::remove(comp_path);
    return same ? 0 : 1;
}
