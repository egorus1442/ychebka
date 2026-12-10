// Булев поиск по индексу data/index.bin (его строит ./indexer).
// Запуск: ./search "акула && !гигантская"    — один запрос
//         ./search < queries.txt            — запросы из стандартного ввода, по одному на строку
#include <chrono>
#include <iostream>

#include "bool_index.hpp"

void run(const BoolIndex& index, const std::string& query) {
    std::cout << "Запрос: " << query << "\n";
    try {
        auto start = std::chrono::steady_clock::now();
        PostingList found = index.search(query);
        double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
        for (int d : found) std::cout << "  " << index.titles[d] << "  (" << index.doc_ids[d] << ")\n";
        std::cout << "Найдено: " << found.size() << ", время: " << ms << " мс\n\n";
    } catch (const std::exception& e) {
        std::cout << "Ошибка в запросе: " << e.what() << "\n\n";
    }
}

int main(int argc, char** argv) {
    BoolIndex index;
    try {
        index = BoolIndex::load("data/index.bin");
    } catch (const std::exception& e) {
        std::cerr << e.what() << "\n";
        return 1;
    }
    if (argc > 1) {
        run(index, argv[1]);
    } else {
        std::string line;
        while (std::getline(std::cin, line))
            if (!line.empty()) run(index, line);
    }
}
