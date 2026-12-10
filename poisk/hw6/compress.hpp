// Сжатие списков документов (postings) для булева индекса: d-gaps + VByte.
#pragma once

#include <cstdint>
#include <stdexcept>
#include <vector>

namespace comp {

// ---------------------------------------------------------------------------
// VByte (variable byte code): число разбивается на куски по 7 бит, младший
// кусок первым. В каждом байте бит 0x80 ("продолжение") означает, что дальше
// есть ещё байт этого же числа; в последнем байте этот бит равен 0.
//
//   0            -> 0x00                              (1 байт)
//   127          -> 0x7F                              (1 байт, старший бит 0)
//   128          -> 0x80 0x01                          (2 байта: 0|0000000, затем 1)
//   300 (=2*128+44) -> 0xAC 0x02
//
// Маленькие числа (частые документы в коротких gap'ах) кодируются одним
// байтом вместо четырёх, как в несжатом формате ДЗ4.
// ---------------------------------------------------------------------------
inline void put_vbyte(std::vector<uint8_t>& out, uint32_t v) {
    while (v >= 0x80) {
        out.push_back(uint8_t(v & 0x7F) | 0x80);
        v >>= 7;
    }
    out.push_back(uint8_t(v));
}

inline uint32_t get_vbyte(const uint8_t* data, size_t& pos) {
    uint32_t v = 0;
    int shift = 0;
    for (;;) {
        uint8_t b = data[pos++];
        v |= uint32_t(b & 0x7F) << shift;
        if (!(b & 0x80)) return v;
        shift += 7;
    }
}

// ---------------------------------------------------------------------------
// d-gaps: список документов хранится как разности соседних номеров
// (list[i] - list[i-1]), первый элемент — разность с условным -1 слева, то
// есть просто сам элемент. Список отсортирован и без повторов (как в ДЗ4),
// поэтому все разности положительны и, как правило, малы для частых слов
// (например, слово встречается в документах 10, 11, 14, 15 -> gaps 10, 1, 3, 1).
// Каждая разность кодируется VByte.
// ---------------------------------------------------------------------------
inline std::vector<uint8_t> encode_postings(const std::vector<int>& list) {
    std::vector<uint8_t> out;
    int prev = 0;
    for (int d : list) {
        put_vbyte(out, uint32_t(d - prev));
        prev = d;
    }
    return out;
}

// Обратное преобразование: читает ровно count чисел из data (data содержит
// len байт — используется для контроля, что весь блок разобран без остатка).
inline std::vector<int> decode_postings(const uint8_t* data, size_t len, size_t count) {
    std::vector<int> out;
    out.reserve(count);
    size_t pos = 0;
    int prev = 0;
    for (size_t i = 0; i < count; ++i) {
        prev += int(get_vbyte(data, pos));
        out.push_back(prev);
    }
    if (pos != len) throw std::runtime_error("повреждённые данные: остался непрочитанный хвост postings");
    return out;
}

}  // namespace comp
