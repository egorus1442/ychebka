// Строит булев индекс по корпусу из ДЗ1 (как ДЗ4) и сохраняет его в сжатом
// виде: списки документов — d-gaps в VByte вместо uint32 "в лоб".
// Дополнительно сохраняет несжатую версию того же индекса (формат ДЗ4) для
// сравнения размеров.
// Запуск: ./indexer
#include <chrono>
#include <cstdio>

#include "compressed_index.hpp"

const std::string COMPRESSED_PATH = "data/index_compressed.bin";
const std::string UNCOMPRESSED_PATH = "data/index_uncompressed.bin";  // формат ДЗ4, для сравнения

int main() {
    auto start = std::chrono::steady_clock::now();
    auto docs = load_docs(DOCS_DIR);
    BoolIndex index = BoolIndex::build(docs);
    fs::create_directories("data");
    index.save(UNCOMPRESSED_PATH);
    save_compressed(index, COMPRESSED_PATH);
    double seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();

    size_t text_bytes = 0, postings = 0, postings_bytes_compressed = 0;
    for (const auto& d : docs) text_bytes += d.text.size();
    for (const auto& [term, list] : index.terms) {
        postings += list.size();
        postings_bytes_compressed += comp::encode_postings(list).size();
    }
    size_t uncompressed = fs::file_size(UNCOMPRESSED_PATH);
    size_t compressed = fs::file_size(COMPRESSED_PATH);

    printf("Документов: %zu\n", docs.size());
    printf("Объём текста: %.1f KB\n", text_bytes / 1024.0);
    printf("Терминов в словаре: %zu\n", index.terms.size());
    printf("Записей в списках: %zu\n", postings);
    printf("Размер индекса ДЗ4 (4 байта на запись): %.1f KB\n", uncompressed / 1024.0);
    printf("Размер сжатого индекса (d-gaps + VByte): %.1f KB\n", compressed / 1024.0);
    printf("  из них сами списки документов: %.1f KB несжатые -> %.1f KB сжатые (%.2f байт на запись)\n",
           postings * 4 / 1024.0, postings_bytes_compressed / 1024.0, double(postings_bytes_compressed) / postings);
    printf("  остальное — словарь терминов и заголовки документов (не сжимается; CIDX добавляет 4 байта длины блока на термин)\n");
    printf("Сжатие всего файла: %.1f%% от несжатого индекса ДЗ4 (%.2fx меньше)\n", 100.0 * compressed / uncompressed,
           double(uncompressed) / compressed);
    printf("Время построения + сохранения обоих файлов: %.3f с\n", seconds);
}
