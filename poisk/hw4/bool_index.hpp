// Булев индекс и булев поиск.
// Блок 1: булев индекс — построение, запись в файл, чтение
// Блок 2: булев поиск — операции И / ИЛИ / НЕ, разбор запроса, выполнение запроса
#pragma once

#include <cstdint>
#include <functional>
#include <map>
#include <stdexcept>

#include "../hw3/index.hpp"

// =============================================================================
// БЛОК 1: БУЛЕВ ИНДЕКС
// Для каждого термина (основы слова) — отсортированный список номеров документов.
// =============================================================================
using PostingList = std::vector<int>;

class BoolIndex {
public:
    std::vector<std::string> doc_ids, titles;
    std::map<std::u32string, PostingList> terms;

    // -------------------------------------------------------------------------
    // Построение: каждый документ токенизируется и стеммится, его номер
    // добавляется в список каждого найденного термина (один раз на документ).
    // -------------------------------------------------------------------------
    static BoolIndex build(const std::vector<Doc>& docs) {
        BoolIndex index;
        for (int d = 0; d < int(docs.size()); ++d) {
            index.doc_ids.push_back(docs[d].id);
            index.titles.push_back(docs[d].title);
            for (const auto& token : tok::tokenize(docs[d].text)) {
                auto& list = index.terms[tok::stem(token)];
                if (list.empty() || list.back() != d) list.push_back(d);
            }
        }
        return index;
    }

    // -------------------------------------------------------------------------
    // Запись в файл. Все числа — uint32, строки — длина + байты UTF-8:
    //   "BIDX" | число документов | для каждого: id, заголовок
    //          | число терминов   | для каждого: термин, длина списка, номера документов
    // -------------------------------------------------------------------------
    void save(const std::string& path) const {
        std::ofstream out(path, std::ios::binary);
        if (!out) throw std::runtime_error("не удалось создать " + path);
        out.write("BIDX", 4);
        write_u32(out, doc_ids.size());
        for (size_t d = 0; d < doc_ids.size(); ++d) write_str(out, doc_ids[d]), write_str(out, titles[d]);
        write_u32(out, terms.size());
        for (const auto& [term, list] : terms) {
            write_str(out, tok::encode(term));
            write_u32(out, list.size());
            for (int d : list) write_u32(out, d);
        }
    }

    // -------------------------------------------------------------------------
    // Чтение из файла в том же формате; без сигнатуры "BIDX" — ошибка.
    // -------------------------------------------------------------------------
    static BoolIndex load(const std::string& path) {
        std::ifstream in(path, std::ios::binary);
        char magic[4];
        if (!in.read(magic, 4) || std::string(magic, 4) != "BIDX")
            throw std::runtime_error("нет индекса " + path + " (сначала запустите ./indexer в hw4)");
        BoolIndex index;
        for (uint32_t d = 0, n = read_u32(in); d < n; ++d) {
            index.doc_ids.push_back(read_str(in));
            index.titles.push_back(read_str(in));
        }
        for (uint32_t t = 0, n = read_u32(in); t < n; ++t) {
            auto& list = index.terms[tok::decode(read_str(in))];
            list.resize(read_u32(in));
            for (int& d : list) d = read_u32(in);
        }
        return index;
    }

    // Поиск по индексу — реализация в блоке 2.
    // Операцию И можно подменить (в ДЗ5 так подключаются прыжки по индексу).
    using AndFn = std::function<PostingList(const PostingList&, const PostingList&)>;
    PostingList search(const std::string& query) const;
    PostingList search(const std::string& query, AndFn and_fn) const;

private:
    // Чтение и запись чисел и строк для save / load.
    static void write_u32(std::ofstream& out, uint32_t v) { out.write(reinterpret_cast<char*>(&v), 4); }
    static void write_str(std::ofstream& out, const std::string& s) { write_u32(out, s.size()), out.write(s.data(), s.size()); }
    static uint32_t read_u32(std::ifstream& in) {
        uint32_t v = 0;
        in.read(reinterpret_cast<char*>(&v), 4);
        return v;
    }
    static std::string read_str(std::ifstream& in) {
        std::string s(read_u32(in), '\0');
        in.read(s.data(), s.size());
        return s;
    }

    struct Lexeme;
    struct Parser;
    static std::vector<Lexeme> lex(const std::u32string& q);
};

// =============================================================================
// БЛОК 2: БУЛЕВ ПОИСК
// Запрос из слов и операторов && (или пробел), ||, !, скобок.
// Приоритет: ! выше &&, && выше ||.
// =============================================================================

// -----------------------------------------------------------------------------
// Операции над отсортированными списками документов, один проход по спискам
// -----------------------------------------------------------------------------
// И: номера, которые есть в обоих списках.
inline PostingList intersect(const PostingList& a, const PostingList& b) {
    PostingList out;
    size_t i = 0, j = 0;
    while (i < a.size() && j < b.size()) {
        if (a[i] == b[j]) out.push_back(a[i]), ++i, ++j;
        else if (a[i] < b[j]) ++i;
        else ++j;
    }
    return out;
}

// ИЛИ: номера, которые есть хотя бы в одном списке.
inline PostingList unite(const PostingList& a, const PostingList& b) {
    PostingList out;
    size_t i = 0, j = 0;
    while (i < a.size() || j < b.size()) {
        if (j == b.size() || (i < a.size() && a[i] < b[j])) out.push_back(a[i++]);
        else if (i == a.size() || b[j] < a[i]) out.push_back(b[j++]);
        else out.push_back(a[i]), ++i, ++j;
    }
    return out;
}

// НЕ: все документы 0..n_docs-1, которых нет в a.
inline PostingList complement(const PostingList& a, int n_docs) {
    PostingList out;
    size_t i = 0;
    for (int d = 0; d < n_docs; ++d) {
        if (i < a.size() && a[i] == d) ++i;
        else out.push_back(d);
    }
    return out;
}

// -----------------------------------------------------------------------------
// Разбиение запроса на лексемы: операторы "&&", "||", "!", "(", ")" и термины.
// Слова проходят ту же токенизацию и стемминг, что и документы.
// -----------------------------------------------------------------------------
struct BoolIndex::Lexeme {
    std::u32string op, term;
};

inline std::vector<BoolIndex::Lexeme> BoolIndex::lex(const std::u32string& q) {
    std::vector<Lexeme> out;
    std::u32string word;
    auto flush = [&] {
        for (const auto& token : tok::tokenize(word)) out.push_back({U"", tok::stem(token)});
        word.clear();
    };
    for (size_t i = 0; i < q.size(); ++i) {
        std::u32string two = q.substr(i, 2);
        if (two == U"&&" || two == U"||") {
            flush(), out.push_back({two, U""}), ++i;
        } else if (q[i] == U'!' || q[i] == U'(' || q[i] == U')') {
            flush(), out.push_back({std::u32string(1, q[i]), U""});
        } else if (q[i] == U' ' || q[i] == U'\t') {
            flush();
        } else {
            word += q[i];
        }
    }
    flush();
    return out;
}

// -----------------------------------------------------------------------------
// Разбор и вычисление запроса рекурсивным спуском:
//   or  := and ("||" and)*
//   and := not (["&&"] not)*
//   not := "!" not | term | "(" or ")"
// Каждая функция сразу возвращает список документов своей части запроса.
// -----------------------------------------------------------------------------
struct BoolIndex::Parser {
    const BoolIndex& index;
    std::vector<Lexeme> tokens;
    size_t pos;
    AndFn and_fn;

    bool next_is(const std::u32string& op) const { return pos < tokens.size() && tokens[pos].op == op; }

    PostingList parse_or() {
        PostingList result = parse_and();
        while (next_is(U"||")) ++pos, result = unite(result, parse_and());
        return result;
    }

    PostingList parse_and() {
        PostingList result = parse_not();
        while (pos < tokens.size() && !next_is(U"||") && !next_is(U")")) {
            if (next_is(U"&&")) ++pos;
            result = and_fn(result, parse_not());
        }
        return result;
    }

    PostingList parse_not() {
        if (pos >= tokens.size()) throw std::runtime_error("запрос оборвался: ожидалось слово");
        const Lexeme& t = tokens[pos++];
        if (t.op == U"!") return complement(parse_not(), int(index.doc_ids.size()));
        if (t.op == U"(") {
            PostingList result = parse_or();
            if (!next_is(U")")) throw std::runtime_error("не хватает «)» в запросе");
            ++pos;
            return result;
        }
        if (!t.op.empty()) throw std::runtime_error("неожиданный оператор «" + tok::encode(t.op) + "»");
        auto it = index.terms.find(t.term);
        return it == index.terms.end() ? PostingList{} : it->second;
    }
};

// -----------------------------------------------------------------------------
// Выполнение запроса: лексемы -> разбор -> отсортированный список документов.
// Ошибки в запросе выбрасываются как std::runtime_error.
// -----------------------------------------------------------------------------
inline PostingList BoolIndex::search(const std::string& query) const { return search(query, intersect); }

inline PostingList BoolIndex::search(const std::string& query, AndFn and_fn) const {
    Parser parser{*this, lex(tok::decode(query)), 0, and_fn};
    PostingList result = parser.parse_or();
    if (parser.pos < parser.tokens.size()) throw std::runtime_error("лишняя «)» в запросе");
    return result;
}
