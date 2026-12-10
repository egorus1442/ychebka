// Размеченные запросы для оценки качества поиска.
// Файл строит hw1/make_qrels.py по метаданным статей (таксономия из карточки,
// категории Википедии), а не по наличию слов запроса в тексте.
// Формат: строка на запрос, «запрос<TAB>id1 id2 ...».
#pragma once

#include <fstream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using Qrels = std::vector<std::pair<std::string, std::vector<std::string>>>;

const std::string QRELS_PATH = "../hw1/data/qrels.tsv";

inline Qrels load_qrels(const std::string& path = QRELS_PATH) {
    std::ifstream in(path);
    if (!in) throw std::runtime_error("нет файла разметки " + path + " (python make_qrels.py в hw1)");
    Qrels out;
    std::string line;
    while (std::getline(in, line)) {
        auto tab = line.find('\t');
        if (tab == std::string::npos) continue;
        std::istringstream ids(line.substr(tab + 1));
        std::vector<std::string> relevant;
        for (std::string id; ids >> id;) relevant.push_back(id);
        out.emplace_back(line.substr(0, tab), relevant);
    }
    return out;
}
