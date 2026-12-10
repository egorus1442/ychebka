// Корпус из ДЗ1 и инвертированный индекс с TF-IDF ранжированием.
#pragma once

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>

#include "tokenizer.hpp"

namespace fs = std::filesystem;

// Программы запускаются из каталога своего ДЗ (hw3, hw4, ...).
const fs::path DOCS_DIR = "../hw1/data/text";

struct Doc {
    std::string id;     // имя файла без расширения, например wikipedia-00001
    std::string title;  // первая строка файла
    std::string text;   // весь файл, включая заголовок
};

// Читает тексты, выделенные в ДЗ1: <dir>/<источник>/<id>.txt
inline std::vector<Doc> load_docs(const fs::path& dir) {
    std::vector<fs::path> files;
    for (const auto& entry : fs::recursive_directory_iterator(dir))
        if (entry.path().extension() == ".txt") files.push_back(entry.path());
    std::sort(files.begin(), files.end());

    std::vector<Doc> docs;
    for (const auto& path : files) {
        std::ifstream in(path);
        std::stringstream buf;
        buf << in.rdbuf();
        Doc doc{path.stem().string(), "", buf.str()};
        doc.title = doc.text.substr(0, doc.text.find('\n'));
        docs.push_back(doc);
    }
    return docs;
}

// Режимы поиска:
//   exact — по словоформам, без стемминга;
//   stem  — по основам, словоформы не важны;
//   bonus — по основам плюс бонус за точное совпадение словоформы.
enum class Mode { Exact, Stem, Bonus };
const double EXACT_BONUS = 0.5;

// Взвешивание:
//   Raw    — (1 + log tf) * log(N / df), без учёта длины документа (ДЗ3);
//   Cosine — то же, делённое на длину вектора документа (схема lnc.ltc, ДЗ7):
//            длинная статья не обгоняет короткую только за счёт числа повторов.
//            Нормировка вектора запроса на порядок выдачи не влияет и опущена.
enum class Weighting { Raw, Cosine };

class Index {
public:
    using Postings = std::unordered_map<std::u32string, std::unordered_map<int, int>>;  // термин -> {документ: tf}

    explicit Index(const std::vector<Doc>& docs, Weighting weighting = Weighting::Raw)
        : docs_(docs), weighting_(weighting) {
        for (int d = 0; d < int(docs.size()); ++d)
            for (const auto& token : tok::tokenize(docs[d].text)) {
                ++exact_[token][d];
                ++stem_[tok::stem(token)][d];
            }
        exact_norm_ = norms(exact_);
        stem_norm_ = norms(stem_);
    }

    // Возвращает номера документов, отсортированные по убыванию релевантности.
    std::vector<int> search(const std::string& query, Mode mode, size_t top = 10) const {
        auto tokens = tok::tokenize(query);
        std::vector<std::u32string> stems;
        for (const auto& t : tokens) stems.push_back(tok::stem(t));

        std::vector<double> scores(docs_.size(), 0.0);
        if (mode == Mode::Exact) {
            add_scores(exact_, exact_norm_, tokens, 1.0, scores);
        } else {
            add_scores(stem_, stem_norm_, stems, 1.0, scores);
            if (mode == Mode::Bonus) add_scores(exact_, exact_norm_, tokens, EXACT_BONUS, scores);
        }

        std::vector<int> found;
        for (int d = 0; d < int(scores.size()); ++d)
            if (scores[d] > 0) found.push_back(d);
        std::stable_sort(found.begin(), found.end(), [&](int a, int b) { return scores[a] > scores[b]; });
        if (found.size() > top) found.resize(top);
        return found;
    }

    const std::vector<Doc>& docs() const { return docs_; }

private:
    // Длина вектора каждого документа: sqrt(сумма (1 + log tf)^2 по его терминам).
    std::vector<double> norms(const Postings& postings) const {
        std::vector<double> norm(docs_.size(), 0.0);
        for (const auto& [term, list] : postings)
            for (const auto& [d, tf] : list) norm[d] += std::pow(1 + std::log(tf), 2);
        for (double& x : norm) x = std::sqrt(x);
        return norm;
    }

    // TF-IDF: сумма (1 + log tf) * log(N / df) по терминам запроса;
    // при Weighting::Cosine вклад делится на длину вектора документа.
    void add_scores(const Postings& postings, const std::vector<double>& norm,
                    const std::vector<std::u32string>& terms, double weight, std::vector<double>& scores) const {
        for (const auto& term : terms) {
            auto it = postings.find(term);
            if (it == postings.end()) continue;
            double idf = std::log(double(docs_.size()) / it->second.size());
            for (const auto& [d, tf] : it->second) {
                double w = (1 + std::log(tf)) * idf;
                scores[d] += weight * (weighting_ == Weighting::Cosine ? w / norm[d] : w);
            }
        }
    }

    std::vector<Doc> docs_;
    Weighting weighting_;
    Postings exact_, stem_;
    std::vector<double> exact_norm_, stem_norm_;
};
