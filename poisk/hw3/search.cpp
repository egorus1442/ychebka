// Поиск по корпусу рыб.
// Запуск: ./search "чем питается окунь" [exact|stem|bonus]
#include <iostream>

#include "index.hpp"

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "Использование: ./search \"запрос\" [exact|stem|bonus]\n";
        return 1;
    }
    std::string mode_name = argc > 2 ? argv[2] : "bonus";
    Mode mode = mode_name == "exact" ? Mode::Exact : mode_name == "stem" ? Mode::Stem : Mode::Bonus;

    Index index(load_docs(DOCS_DIR));
    int rank = 0;
    for (int d : index.search(argv[1], mode))
        std::cout << ++rank << ". " << index.docs()[d].title << "  (" << index.docs()[d].id << ")\n";
}
