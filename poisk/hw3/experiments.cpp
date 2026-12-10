// Эксперименты ДЗ3: статистика токенизации, скорость, закон Ципфа, качество поиска.
// Запуск: ./experiments  (график сохраняется в zipf.svg)
#include <chrono>
#include <cstdio>
#include <iostream>
#include <map>
#include <set>

#include "index.hpp"
#include "qrels.hpp"

using tok::encode;


double seconds_since(std::chrono::steady_clock::time_point start) {
    return std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
}

// ---------------------------------------------------------------------------
// 1. Статистика токенизации
// ---------------------------------------------------------------------------
void tokenization_stats(const std::string& corpus) {
    auto tokens = tok::tokenize(corpus);
    std::map<std::u32string, int> counts;
    std::set<std::u32string> stems;
    size_t total_len = 0;
    for (const auto& t : tokens) {
        ++counts[t];
        stems.insert(tok::stem(t));
        total_len += t.size();
    }
    printf("## Токенизация\n");
    printf("Объём текста: %.1f KB\n", corpus.size() / 1024.0);
    printf("Количество токенов: %zu\n", tokens.size());
    printf("Уникальных токенов: %zu\n", counts.size());
    printf("Уникальных основ (после стемминга): %zu\n", stems.size());
    printf("Средняя длина токена: %.2f симв.\n", double(total_len) / tokens.size());

    std::vector<std::pair<int, std::u32string>> by_freq;
    for (const auto& [t, n] : counts) by_freq.push_back({n, t});
    std::sort(by_freq.rbegin(), by_freq.rend());

    auto show = [&](const char* name, auto check) {
        printf("Примеры, %s:", name);
        int shown = 0;
        for (const auto& [n, t] : by_freq)
            if (check(t) && shown++ < 15) printf(" %s(%d)", encode(t).c_str(), n);
        printf("\n");
    };
    show("однобуквенные", [](const std::u32string& t) { return t.size() == 1 && !(t[0] >= U'0' && t[0] <= U'9'); });
    show("с цифрами", [](const std::u32string& t) {
        return std::any_of(t.begin(), t.end(), [](char32_t c) { return c >= U'0' && c <= U'9'; });
    });
    show("с дефисом", [](const std::u32string& t) { return t.find(U'-') != std::u32string::npos; });
    show("латиница", [](const std::u32string& t) {
        return std::all_of(t.begin(), t.end(), [](char32_t c) { return c >= U'a' && c <= U'z'; });
    });

    printf("Примеры стемминга:");
    for (const char* w : {"акулами", "акулы", "сомы", "сома", "карпов", "карповых", "усами", "усики", "иваси",
                          "питается", "питание", "размножение", "акулы-домового", "глубоководные"})
        printf(" %s→%s", w, encode(tok::stem(tok::decode(w))).c_str());
    printf("\n");
}

// ---------------------------------------------------------------------------
// 2. Скорость: первые 1/16, 1/8, 1/4, 1/2 корпуса и весь корпус
// ---------------------------------------------------------------------------
void timing(const std::string& corpus) {
    printf("\n## Скорость токенизации\n");
    printf("| Объём, KB | Время, с | мс на KB | KB/с |\n|---:|---:|---:|---:|\n");
    for (int part : {16, 8, 4, 2, 1}) {
        std::string data = corpus.substr(0, corpus.size() / part);
        double kb = data.size() / 1024.0, best = 1e9;
        for (int run = 0; run < 3; ++run) {
            auto start = std::chrono::steady_clock::now();
            auto tokens = tok::tokenize(data);
            best = std::min(best, seconds_since(start));
        }
        printf("| %.0f | %.4f | %.4f | %.0f |\n", kb, best, best * 1000 / kb, kb / best);
    }

    auto tokens = tok::tokenize(corpus);
    auto start = std::chrono::steady_clock::now();
    size_t sink = 0;
    for (const auto& t : tokens) sink += tok::stem(t).size();
    double elapsed = seconds_since(start);
    printf("Стемминг корпуса: %.4f с, %.4f мс на KB (%zu)\n", elapsed, elapsed * 1000 / (corpus.size() / 1024.0),
           sink % 10);
}

// ---------------------------------------------------------------------------
// 3. Закон Ципфа и Мандельброта, график в SVG
// ---------------------------------------------------------------------------
void zipf(const std::string& corpus) {
    std::unordered_map<std::u32string, int> counts;
    for (const auto& t : tok::tokenize(corpus)) ++counts[t];
    std::vector<std::pair<int, std::u32string>> by_freq;
    for (const auto& [t, c] : counts) by_freq.push_back({c, t});
    std::sort(by_freq.rbegin(), by_freq.rend());
    std::vector<double> freqs;
    for (const auto& [c, t] : by_freq) freqs.push_back(c);
    size_t n = freqs.size();

    // Мандельброт: f = P / (r + rho)^B. Перебираем rho, а B и P находим
    // линейной регрессией log f = log P - B * log(r + rho).
    double best_err = 1e18, rho = 0, b = 1, p = freqs[0];
    for (double r0 = 0; r0 <= 200; r0 += 0.5) {
        double sx = 0, sy = 0, sxx = 0, sxy = 0;
        for (size_t i = 0; i < n; ++i) {
            double x = std::log(i + 1 + r0), y = std::log(freqs[i]);
            sx += x, sy += y, sxx += x * x, sxy += x * y;
        }
        double slope = (n * sxy - sx * sy) / (n * sxx - sx * sx), intercept = (sy - slope * sx) / n, err = 0;
        for (size_t i = 0; i < n; ++i) {
            double d = std::log(freqs[i]) - (intercept + slope * std::log(i + 1 + r0));
            err += d * d;
        }
        if (err < best_err) best_err = err, rho = r0, b = -slope, p = std::exp(intercept);
    }
    double c = freqs[0];
    printf("\n## Закон Ципфа\n");
    printf("Самые частые:");
    for (size_t i = 0; i < 15 && i < n; ++i) printf(" %s(%d)", encode(by_freq[i].second).c_str(), by_freq[i].first);
    printf("\n");
    printf("Ципф: f = %.0f / r\n", c);
    printf("Мандельброт: f = %.0f / (r + %.1f)^%.3f\n", p, rho, b);
    size_t hapax = std::count(freqs.begin(), freqs.end(), 1.0);
    printf("Встречаются один раз: %zu терминов (%.0f%%)\n", hapax, 100.0 * hapax / n);

    // Логарифмические оси: x — ранг от 1 до 10^RX, y — частота от 0.1 до 10^FY.
    const double W = 800, H = 600, L = 70, R = 20, T = 40, B = 60;
    const int RX = int(std::ceil(std::log10(double(n)))), FY = int(std::ceil(std::log10(freqs[0])));
    auto sx = [&](double r) { return L + std::log10(r) / RX * (W - L - R); };
    auto sy = [&](double f) { return T + (FY - std::log10(f)) / (FY + 1) * (H - T - B); };
    std::ofstream svg("zipf.svg");
    svg << "<svg xmlns='http://www.w3.org/2000/svg' width='" << W << "' height='" << H
        << "' font-family='sans-serif' font-size='13'>\n<rect width='100%' height='100%' fill='white'/>\n";
    for (int k = 0; k <= RX; ++k) {
        double x = sx(std::pow(10, k));
        svg << "<line x1='" << x << "' y1='" << T << "' x2='" << x << "' y2='" << H - B << "' stroke='#ddd'/>"
            << "<text x='" << x << "' y='" << H - B + 18 << "' text-anchor='middle'>10^" << k << "</text>\n";
    }
    for (int k = 0; k <= FY + 1; ++k) {
        double y = sy(std::pow(10, k - 1));
        svg << "<line x1='" << L << "' y1='" << y << "' x2='" << W - R << "' y2='" << y << "' stroke='#ddd'/>"
            << "<text x='" << L - 6 << "' y='" << y + 4 << "' text-anchor='end'>10^" << k - 1 << "</text>\n";
    }
    svg << "<text x='" << W / 2 << "' y='" << H - 15 << "' text-anchor='middle'>ранг термина</text>\n"
        << "<text x='18' y='" << H / 2 << "' text-anchor='middle' transform='rotate(-90 18 " << H / 2
        << ")'>частота</text>\n"
        << "<text x='" << W / 2 << "' y='24' text-anchor='middle' font-size='16'>"
        << "Распределение терминов по частотам</text>\n";
    // Сотни тысяч точек сливаются в линию; рисуем первые 1000 и далее ранги с шагом ×1.002.
    for (double r = 1; r <= n; r = r < 1000 ? r + 1 : r * 1.002) {
        size_t i = size_t(r) - 1;
        svg << "<circle cx='" << sx(i + 1) << "' cy='" << sy(freqs[i]) << "' r='1.5' fill='#1f77b4'/>\n";
    }
    auto line = [&](auto f, const char* color) {
        svg << "<polyline fill='none' stroke='" << color << "' stroke-width='2' points='";
        for (double r = 1; r <= n; r *= 1.1) svg << sx(r) << "," << sy(f(r)) << " ";
        svg << "'/>\n";
    };
    line([&](double r) { return c / r; }, "#ff7f0e");
    line([&](double r) { return p / std::pow(r + rho, b); }, "#2ca02c");
    char legend[256];
    snprintf(legend, sizeof legend, "Ципф: %.0f / r", c);
    svg << "<text x='" << W - 300 << "' y='70' fill='#1f77b4'>• корпус</text>\n"
        << "<text x='" << W - 300 << "' y='90' fill='#ff7f0e'>— " << legend << "</text>\n";
    snprintf(legend, sizeof legend, "Мандельброт: %.0f / (r + %.1f)^%.2f", p, rho, b);
    svg << "<text x='" << W - 300 << "' y='110' fill='#2ca02c'>— " << legend << "</text>\n</svg>\n";
}

// ---------------------------------------------------------------------------
// 4. Качество поиска: P@5 и AP@10 (AP нормируется на min(|R|, 10))
// ---------------------------------------------------------------------------
void evaluate(const Index& index) {
    const Qrels QUERIES = load_qrels();
    const std::vector<std::pair<const char*, Mode>> modes = {
        {"exact", Mode::Exact}, {"stem", Mode::Stem}, {"bonus", Mode::Bonus}};
    printf("\n## Качество поиска (P@5 / AP@10)\n| Запрос | exact | stem | bonus |\n|---|---:|---:|---:|\n");
    std::vector<double> sum_p5(modes.size()), sum_ap(modes.size());
    for (const auto& [query, relevant_list] : QUERIES) {
        std::set<std::string> relevant(relevant_list.begin(), relevant_list.end());
        printf("| %s |", query.c_str());
        for (size_t m = 0; m < modes.size(); ++m) {
            auto found = index.search(query, modes[m].second, 10);
            int hits = 0, hits5 = 0;
            double ap = 0;
            for (size_t r = 0; r < found.size(); ++r)
                if (relevant.count(index.docs()[found[r]].id)) {
                    ++hits;
                    ap += double(hits) / (r + 1);
                    if (r < 5) ++hits5;
                }
            ap /= std::min<size_t>(relevant.size(), 10);
            sum_p5[m] += hits5 / 5.0;
            sum_ap[m] += ap;
            printf(" %.2f / %.2f |", hits5 / 5.0, ap);
        }
        printf("\n");
    }
    printf("| **Среднее** |");
    for (size_t m = 0; m < modes.size(); ++m)
        printf(" **%.3f / %.3f** |", sum_p5[m] / QUERIES.size(), sum_ap[m] / QUERIES.size());
    printf("\n");
}

int main() {
    auto docs = load_docs(DOCS_DIR);
    std::string corpus;
    for (const auto& d : docs) corpus += d.text + "\n";

    tokenization_stats(corpus);
    timing(corpus);
    zipf(corpus);
    evaluate(Index(docs));
}
