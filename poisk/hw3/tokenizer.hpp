// Токенизация и стемминг русского текста.
//
// Правила токенизации:
// 1. Токен — непрерывная последовательность букв (кириллица, латиница) и цифр.
// 2. Части, соединённые дефисом без пробелов, остаются одним токеном:
//    «акула-домовой», «рыба-лента», «северо-западный».
// 3. Всё остальное (пробелы, пунктуация, тире, кавычки, скобки) — разделители.
// 4. Токены приводятся к нижнему регистру, «ё» заменяется на «е».
//
// Стемминг — алгоритм Портера для русского языка (Snowball):
// https://snowballstem.org/algorithms/russian/stemmer.html
#pragma once

#include <string>
#include <vector>

namespace tok {

// ---------------------------------------------------------------------------
// UTF-8 <-> UTF-32
// ---------------------------------------------------------------------------
inline std::u32string decode(const std::string& s) {
    std::u32string out;
    out.reserve(s.size());
    for (size_t i = 0; i < s.size();) {
        unsigned char c = s[i];
        int len = c < 0x80 ? 1 : (c >> 5) == 0x6 ? 2 : (c >> 4) == 0xE ? 3 : (c >> 3) == 0x1E ? 4 : 1;
        char32_t cp = len == 1 ? c : c & (0xFF >> (len + 1));
        for (int k = 1; k < len && i + k < s.size(); ++k) cp = (cp << 6) | (s[i + k] & 0x3F);
        out.push_back(cp);
        i += len;
    }
    return out;
}

inline std::string encode(const std::u32string& s) {
    std::string out;
    for (char32_t c : s) {
        if (c < 0x80) {
            out += char(c);
        } else if (c < 0x800) {
            out += char(0xC0 | (c >> 6));
            out += char(0x80 | (c & 0x3F));
        } else if (c < 0x10000) {
            out += char(0xE0 | (c >> 12));
            out += char(0x80 | ((c >> 6) & 0x3F));
            out += char(0x80 | (c & 0x3F));
        } else {
            out += char(0xF0 | (c >> 18));
            out += char(0x80 | ((c >> 12) & 0x3F));
            out += char(0x80 | ((c >> 6) & 0x3F));
            out += char(0x80 | (c & 0x3F));
        }
    }
    return out;
}

// ---------------------------------------------------------------------------
// Токенизация
// ---------------------------------------------------------------------------
inline bool is_cyrillic(char32_t c) { return (c >= U'а' && c <= U'я') || c == U'ё'; }

inline char32_t lower(char32_t c) {
    if (c >= U'А' && c <= U'Я') return c + 0x20;
    if (c >= U'A' && c <= U'Z') return c + 0x20;
    if (c == U'Ё' || c == U'ё') return U'е';
    return c;
}

inline bool is_alnum(char32_t c) {
    c = lower(c);
    return is_cyrillic(c) || (c >= U'a' && c <= U'z') || (c >= U'0' && c <= U'9');
}

inline std::vector<std::u32string> tokenize(const std::u32string& text) {
    std::vector<std::u32string> tokens;
    std::u32string cur;
    for (size_t i = 0; i < text.size(); ++i) {
        char32_t c = text[i];
        if (is_alnum(c)) {
            cur += lower(c);
        } else if (c == U'-' && !cur.empty() && i + 1 < text.size() && is_alnum(text[i + 1])) {
            cur += c;
        } else if (!cur.empty()) {
            tokens.push_back(cur);
            cur.clear();
        }
    }
    if (!cur.empty()) tokens.push_back(cur);
    return tokens;
}

inline std::vector<std::u32string> tokenize(const std::string& utf8) { return tokenize(decode(utf8)); }

// ---------------------------------------------------------------------------
// Стеммер Портера для русского языка
// ---------------------------------------------------------------------------
namespace detail {

using Endings = std::vector<std::u32string>;

// Окончания группы 1 должны стоять после «а» или «я», группы 2 — после чего угодно.
const Endings PERFECTIVE1 = {U"в", U"вши", U"вшись"};
const Endings PERFECTIVE2 = {U"ив", U"ивши", U"ившись", U"ыв", U"ывши", U"ывшись"};
const Endings REFLEXIVE = {U"ся", U"сь"};
const Endings ADJECTIVE = {U"ее", U"ие", U"ые", U"ое", U"ими", U"ыми", U"ей", U"ий", U"ый", U"ой", U"ем", U"им",
                           U"ым", U"ом", U"его", U"ого", U"ему", U"ому", U"их", U"ых", U"ую", U"юю", U"ая", U"яя",
                           U"ою", U"ею"};
const Endings PARTICIPLE1 = {U"ем", U"нн", U"вш", U"ющ", U"щ"};
const Endings PARTICIPLE2 = {U"ивш", U"ывш", U"ующ"};
const Endings VERB1 = {U"ла", U"на", U"ете", U"йте", U"ли", U"й", U"л", U"ем", U"н",
                       U"ло", U"но", U"ет", U"ют", U"ны", U"ть", U"ешь", U"нно"};
const Endings VERB2 = {U"ила", U"ыла", U"ена", U"ейте", U"уйте", U"ите", U"или", U"ыли", U"ей", U"уй",
                       U"ил", U"ыл", U"им", U"ым", U"ен", U"ило", U"ыло", U"ено", U"ят", U"ует",
                       U"уют", U"ит", U"ыт", U"ены", U"ить", U"ыть", U"ишь", U"ую", U"ю"};
const Endings NOUN = {U"а", U"ев", U"ов", U"ие", U"ье", U"е", U"иями", U"ями", U"ами", U"еи", U"ии", U"и",
                      U"ией", U"ей", U"ой", U"ий", U"й", U"иям", U"ям", U"ием", U"ем", U"ам", U"ом", U"о",
                      U"у", U"ах", U"иях", U"ях", U"ы", U"ь", U"ию", U"ью", U"ю", U"ия", U"ья", U"я"};
const Endings SUPERLATIVE = {U"ейш", U"ейше"};
const Endings DERIVATIONAL = {U"ост", U"ость"};
const Endings NONE = {};

inline bool is_vowel(char32_t c) { return std::u32string(U"аеиоуыэюя").find(c) != std::u32string::npos; }

inline bool ends_with(const std::u32string& w, const std::u32string& e) {
    return w.size() >= e.size() && w.compare(w.size() - e.size(), e.size(), e) == 0;
}

// Ищет самое длинное окончание из endings/after_aya, начинающееся не раньше start,
// и удаляет его. Перед окончанием из after_aya должна стоять «а» или «я».
inline bool remove(std::u32string& w, size_t start, const Endings& endings, const Endings& after_aya = NONE) {
    size_t best = 0;
    bool need_aya = false;
    for (int g = 0; g < 2; ++g)
        for (const auto& e : g == 0 ? endings : after_aya)
            if (e.size() > best && ends_with(w, e) && w.size() - e.size() >= start) {
                best = e.size();
                need_aya = g == 1;
            }
    if (best == 0) return false;
    size_t pos = w.size() - best;
    if (need_aya && (pos <= start || (w[pos - 1] != U'а' && w[pos - 1] != U'я'))) return false;
    w.erase(pos);
    return true;
}

// Позиция после первой согласной, следующей за гласной, начиная с from.
inline size_t region(const std::u32string& w, size_t from) {
    for (size_t i = from + 1; i < w.size(); ++i)
        if (!is_vowel(w[i]) && is_vowel(w[i - 1])) return i + 1;
    return w.size();
}

inline std::u32string stem_word(std::u32string w) {
    size_t rv = 0;
    while (rv < w.size() && !is_vowel(w[rv])) ++rv;
    if (rv == w.size()) return w;
    ++rv;
    size_t r2 = region(w, region(w, 0));

    // Шаг 1: деепричастие или (возвратность + прилагательное/глагол/существительное).
    if (!remove(w, rv, PERFECTIVE2, PERFECTIVE1)) {
        remove(w, rv, REFLEXIVE);
        if (remove(w, rv, ADJECTIVE)) {
            remove(w, rv, PARTICIPLE2, PARTICIPLE1);
        } else if (!remove(w, rv, VERB2, VERB1)) {
            remove(w, rv, NOUN);
        }
    }
    // Шаг 2: конечное «и».
    remove(w, rv, {U"и"});
    // Шаг 3: словообразовательный суффикс в R2.
    remove(w, r2, DERIVATIONAL);
    // Шаг 4: «нн» -> «н», превосходная степень, мягкий знак.
    if (ends_with(w, U"нн") && w.size() - 2 >= rv) {
        w.pop_back();
    } else if (remove(w, rv, SUPERLATIVE)) {
        if (ends_with(w, U"нн") && w.size() - 2 >= rv) w.pop_back();
    } else {
        remove(w, rv, {U"ь"});
    }
    return w;
}

}  // namespace detail

// Стемминг токена. Части через дефис обрабатываются отдельно
// («акулы-домового» -> «акул-домов»), токены без кириллицы не меняются.
inline std::u32string stem(const std::u32string& token) {
    std::u32string out, part;
    for (size_t i = 0; i <= token.size(); ++i) {
        if (i == token.size() || token[i] == U'-') {
            bool cyr = !part.empty() && is_cyrillic(part[0]);
            out += cyr ? detail::stem_word(part) : part;
            if (i < token.size()) out += U'-';
            part.clear();
        } else {
            part += token[i];
        }
    }
    return out;
}

}  // namespace tok
