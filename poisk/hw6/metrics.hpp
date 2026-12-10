// Метрики качества поиска и размеченные запросы.
// Разметка релевантности общая с ДЗ3: строится по метаданным статей
// (таксономия, категории), а не по наличию слов запроса в тексте.
// Релевантность бинарная: rel = 1 (релевантен) или 0.
#pragma once

#include <algorithm>
#include <cmath>
#include <set>
#include <string>
#include <utility>
#include <vector>

#include "../hw3/qrels.hpp"

namespace metrics {

// Разметка читается из файла (hw1/data/qrels.tsv), см. ../hw3/qrels.hpp.
inline const Qrels& queries() {
    static const Qrels q = load_qrels();
    return q;
}

// Все метрики считаются по первым K позициям выдачи.
const size_t K = 10;

struct Scores {
    double p5 = 0, p10 = 0, ap = 0, dcg = 0, ndcg = 0, err = 0;

    Scores& operator+=(const Scores& o) {
        p5 += o.p5, p10 += o.p10, ap += o.ap, dcg += o.dcg, ndcg += o.ndcg, err += o.err;
        return *this;
    }
    Scores operator/(double n) const { return {p5 / n, p10 / n, ap / n, dcg / n, ndcg / n, err / n}; }
};

// found — id документов в порядке выдачи, relevant — размеченные релевантные.
//   P@k   = (релевантных среди первых k) / k
//   AP@K  = сумма P@i по позициям i релевантных документов / min(|relevant|, K)
//   DCG@K = сумма (2^rel_i - 1) / log2(i + 1)
//   NDCG  = DCG / IDCG, IDCG — DCG идеальной выдачи (все релевантные сверху)
//   ERR@K = сумма (1/r) * R_r * П_{i<r}(1 - R_i), R = (2^rel - 1) / 2^max_rel;
//           при бинарной релевантности R = 0.5 для релевантного документа
inline Scores evaluate(const std::vector<std::string>& found, const std::set<std::string>& relevant) {
    Scores s;
    int hits = 0;
    double not_stopped = 1;
    for (size_t i = 0; i < found.size() && i < K; ++i) {
        int rel = relevant.count(found[i]) ? 1 : 0;
        if (!rel) continue;
        ++hits;
        if (i < 5) s.p5 += 1;
        s.p10 += 1;
        s.ap += double(hits) / (i + 1);
        s.dcg += 1 / std::log2(i + 2.0);
        s.err += not_stopped * 0.5 / (i + 1);
        not_stopped *= 0.5;
    }
    s.p5 /= 5, s.p10 /= double(K);
    s.ap /= std::min(relevant.size(), K);
    double idcg = 0;
    for (size_t i = 0; i < relevant.size() && i < K; ++i) idcg += 1 / std::log2(i + 2.0);
    s.ndcg = idcg > 0 ? s.dcg / idcg : 0;
    return s;
}

}  // namespace metrics
