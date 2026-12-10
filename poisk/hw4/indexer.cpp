// Строит булев индекс по корпусу из ДЗ1 и сохраняет его в data/index.bin.
// Запуск: ./indexer
#include <chrono>
#include <cstdio>

#include "bool_index.hpp"

const std::string INDEX_PATH = "data/index.bin";

int main() {
    auto start = std::chrono::steady_clock::now();
    auto docs = load_docs(DOCS_DIR);
    BoolIndex index = BoolIndex::build(docs);
    fs::create_directories("data");
    index.save(INDEX_PATH);
    double seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();

    size_t text_bytes = 0, postings = 0, term_bytes = 0;
    for (const auto& d : docs) text_bytes += d.text.size();
    for (const auto& [term, list] : index.terms) postings += list.size(), term_bytes += tok::encode(term).size();
    double kb = text_bytes / 1024.0;

    printf("Документов: %zu\n", docs.size());
    printf("Объём текста: %.1f KB\n", kb);
    printf("Терминов в словаре: %zu\n", index.terms.size());
    printf("Средняя длина термина: %.2f байт\n", double(term_bytes) / index.terms.size());
    printf("Всего записей в списках: %zu (в среднем %.2f документа на термин)\n", postings,
           double(postings) / index.terms.size());
    printf("Размер индекса: %.1f KB (%s)\n", fs::file_size(INDEX_PATH) / 1024.0, INDEX_PATH.c_str());
    printf("Время построения: %.3f с, %.3f мс на KB, %.2f мс на документ\n", seconds, seconds * 1000 / kb,
           seconds * 1000 / docs.size());
}
