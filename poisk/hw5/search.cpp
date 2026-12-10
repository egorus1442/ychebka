// Булев поиск ДЗ4, где И выполняется с прыжками или без — режим берётся из конфига.
// Запуск: ./search "сом && амур" [config.yaml]
#include <iostream>

#include "skips.hpp"

// Читает строки вида «ключ: значение», пропуская комментарии и пустые строки.
std::map<std::string, std::string> load_config(const std::string& path) {
    std::map<std::string, std::string> config;
    std::ifstream in(path);
    if (!in) throw std::runtime_error("не удалось открыть конфиг " + path);
    std::string line;
    while (std::getline(in, line)) {
        line = line.substr(0, line.find('#'));
        auto colon = line.find(':');
        if (colon == std::string::npos) continue;
        auto trim = [](std::string s) {
            s.erase(0, s.find_first_not_of(" \t"));
            s.erase(s.find_last_not_of(" \t\r") + 1);
            return s;
        };
        config[trim(line.substr(0, colon))] = trim(line.substr(colon + 1));
    }
    return config;
}

// Переводит настройки skips и step в шаг для intersect.
size_t step_from_config(const std::map<std::string, std::string>& config) {
    auto skips = config.count("skips") ? config.at("skips") : "true";
    if (skips == "false") return NO_SKIPS;
    if (skips != "true") throw std::runtime_error("skips должно быть true или false, а не «" + skips + "»");
    auto step = config.count("step") ? config.at("step") : "sqrt";
    if (step == "sqrt") return SQRT_STEP;
    int value = std::stoi(step);
    if (value < 2) throw std::runtime_error("step должен быть sqrt или числом не меньше 2");
    return size_t(value);
}

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "Использование: ./search \"запрос\" [config.yaml]\n";
        return 1;
    }
    size_t step;
    BoolIndex index;
    PostingList found;
    Stats st;
    try {
        step = step_from_config(load_config(argc > 2 ? argv[2] : "config.yaml"));
        index = BoolIndex::load(INDEX_PATH);
        found = search_with_skips(index, argv[1], step, st);
    } catch (const std::exception& e) {
        std::cerr << "Ошибка: " << e.what() << "\n";
        return 1;
    }

    std::cout << "Режим: "
              << (step == NO_SKIPS ? "без прыжков" : step == SQRT_STEP ? "с прыжками, шаг √n" : "с прыжками, шаг " + std::to_string(step))
              << "\n";
    for (int d : found) std::cout << index.titles[d] << "  (" << index.doc_ids[d] << ")\n";
    std::cout << "Найдено: " << found.size() << "\n"
              << "Сравнений: " << st.comparisons << ", прыжков: " << st.skips << "\n";
}
