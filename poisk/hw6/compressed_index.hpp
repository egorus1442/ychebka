// Сжатое чтение/запись булева индекса из ДЗ4. Структура индекса (BoolIndex),
// операции И/ИЛИ/НЕ и разбор запроса не меняются — меняется только формат
// файла: списки документов хранятся как d-gaps в VByte вместо uint32 "в лоб".
// После load_compressed() получается обычный BoolIndex, и весь поиск из ДЗ4
// работает без изменений.
#pragma once

#include <cstdint>
#include <fstream>
#include <stdexcept>

#include "../hw4/bool_index.hpp"
#include "compress.hpp"

const std::string MAGIC_COMPRESSED = "CIDX";

// -----------------------------------------------------------------------------
// Формат файла (все размеры — uint32, строки — длина + байты UTF-8):
//   "CIDX"
//   число документов
//     для каждого: id документа, заголовок
//   число терминов
//     для каждого (по алфавиту): термин, число документов в списке,
//                                 длина сжатых байт, сами байты (d-gaps в VByte)
// Отличие от формата ДЗ4 ("BIDX"): список документов записан не как
// "число int32 по 4 байта", а как переменное число байт на весь список.
// -----------------------------------------------------------------------------
inline void save_compressed(const BoolIndex& index, const std::string& path) {
    std::ofstream out(path, std::ios::binary);
    if (!out) throw std::runtime_error("не удалось создать " + path);
    auto write_u32 = [&](uint32_t v) { out.write(reinterpret_cast<char*>(&v), 4); };
    auto write_str = [&](const std::string& s) {
        write_u32(uint32_t(s.size()));
        out.write(s.data(), std::streamsize(s.size()));
    };

    out.write(MAGIC_COMPRESSED.data(), 4);
    write_u32(uint32_t(index.doc_ids.size()));
    for (size_t d = 0; d < index.doc_ids.size(); ++d) write_str(index.doc_ids[d]), write_str(index.titles[d]);

    write_u32(uint32_t(index.terms.size()));
    for (const auto& [term, list] : index.terms) {
        write_str(tok::encode(term));
        write_u32(uint32_t(list.size()));
        std::vector<uint8_t> bytes = comp::encode_postings(list);
        write_u32(uint32_t(bytes.size()));
        out.write(reinterpret_cast<const char*>(bytes.data()), std::streamsize(bytes.size()));
    }
}

inline BoolIndex load_compressed(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    char magic[4];
    if (!in.read(magic, 4) || std::string(magic, 4) != MAGIC_COMPRESSED)
        throw std::runtime_error("нет сжатого индекса " + path + " (сначала запустите ./indexer в hw6)");

    auto read_u32 = [&] {
        uint32_t v = 0;
        in.read(reinterpret_cast<char*>(&v), 4);
        return v;
    };
    auto read_str = [&] {
        std::string s(read_u32(), '\0');
        in.read(s.data(), std::streamsize(s.size()));
        return s;
    };

    BoolIndex index;
    for (uint32_t d = 0, n = read_u32(); d < n; ++d) {
        index.doc_ids.push_back(read_str());
        index.titles.push_back(read_str());
    }
    for (uint32_t t = 0, n = read_u32(); t < n; ++t) {
        std::u32string term = tok::decode(read_str());
        uint32_t count = read_u32();
        uint32_t byte_len = read_u32();
        std::vector<uint8_t> bytes(byte_len);
        in.read(reinterpret_cast<char*>(bytes.data()), byte_len);
        index.terms[term] = comp::decode_postings(bytes.data(), byte_len, count);
    }
    return index;
}
