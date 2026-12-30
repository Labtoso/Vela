// Vela Cheats: Datenbank, An- und Ausschalten, Merken, Werte-Suche.
// Ohne Oberfläche, damit sich alles am Rechner prüfen lässt (test/).
#pragma once
#include <switch.h>
#include <zlib.h>
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <sys/stat.h>
#include <vector>
#include "dmntcht.h"

#ifndef SD
#define SD "sdmc:"
#endif

namespace kern {

constexpr const char *Database = SD "/config/vela/cheats.vdb";
constexpr const char *StateDir = SD "/config/vela/cheats";
constexpr const char *Settings = SD "/config/vela/cheats/merken_aus";
constexpr const char *HitsFile = SD "/config/vela/cheats/suche.tmp";
constexpr const char *SnapFile = SD "/config/vela/cheats/abbild.tmp";
constexpr size_t MaxWords = 0x100;          // je Cheat
constexpr size_t MaxProgram = 0x400;        // alle eingeschalteten zusammen
constexpr size_t MaxFileCheats = 126;
constexpr size_t MaxFileSize = 60 * 1024;   // Atmosphère liest höchstens 64 KB

enum Role : u8 { Normal = 0, Master = 1, Required = 2 };

struct Cheat {
    std::string name;
    std::vector<u32> code;          // so läuft er, mit eigenen Werten und Taste
    std::vector<u32> base;          // wie in der Datenbank, leer = unverändert
    std::map<u16, u32> edits;       // Wort in base -> eigener Wert
    u32 keys = 0;                   // läuft nur, solange diese Tasten gehalten werden
    u8 role = Normal;
    u8 group = 0;
    bool stored = false;    // steht in der Datenbank
    s32 slot = -1;          // Nummer bei Atmosphère, -1 = nicht geladen
    bool on = false;
    std::vector<u16> needs; // Grundlagen, ohne die er nicht läuft
};

struct Patch {              // ein fester Wert im Programmcode des Spiels
    u64 offset;
    u64 value;
    u8 width;
    bool always;            // außerhalb jeder Tastenabfrage
};

inline std::string text(const char *format, auto... values) {
    char buffer[256];
    snprintf(buffer, sizeof(buffer), format, values...);
    return buffer;
}

inline std::string readFile(const std::string &path) {
    std::string out;
    if (FILE *file = fopen(path.c_str(), "rb")) {
        char buffer[4096];
        for (size_t n; (n = fread(buffer, 1, sizeof(buffer), file)) > 0;)
            out.append(buffer, n);
        fclose(file);
    }
    return out;
}

inline void makeParents(const std::string &path) {
    for (size_t i = path.find('/') + 1; (i = path.find('/', i)) != std::string::npos; i++)
        mkdir(path.substr(0, i).c_str(), 0777);
}

inline bool writeFile(const std::string &path, const std::string &content) {
    makeParents(path);
    const std::string fresh = path + ".neu";
    FILE *file = fopen(fresh.c_str(), "wb");
    if (!file) return false;
    const bool ok = fwrite(content.data(), 1, content.size(), file) == content.size();
    if (fclose(file) != 0 || !ok) { remove(fresh.c_str()); return false; }
    remove(path.c_str());
    return rename(fresh.c_str(), path.c_str()) == 0;
}

// Länge eines Befehls in Wörtern, wie Atmosphère sie liest.
inline size_t length(u32 w) {
    const auto wide = [](u32 bits) -> size_t { return bits == 8 ? 2 : 1; };
    switch (w >> 28) {
        case 0: case 1: return 2 + wide(w >> 24 & 15);
        case 3: return (w >> 24 & 15) ? 1 : 2;
        case 4: case 6: return 3;
        case 5: case 7: return 2;
        case 9: return (w >> 8 & 15) ? 1 + wide(w >> 24 & 15) : 1;
        case 10: { const u32 kind = w >> 8 & 15; return kind == 2 || kind == 4 || kind == 5 ? 2 : 1; }
        case 12:
            if ((w >> 24 & 15) == 0) {
                const u32 kind = w >> 8 & 15;
                return kind == 4 ? 1 + wide(w >> 20 & 15) : kind == 0 || kind == 2 ? 2 : 1;
            }
            return (w >> 24 & 15) == 4 ? 3 : 1;
        default: return 1;
    }
}

// Register, die ein Befehl beschreibt, eins je Bit.
inline u32 written(u32 w) {
    const u32 op = w >> 28, target = 1u << (w >> 16 & 15);
    if (op == 4 || op == 5 || op == 7 || op == 9 || op == 3) return target;
    if ((op == 6 || op == 10) && (w >> 12 & 15)) return target;
    return op == 12 && (w >> 24 & 15) >= 1 && (w >> 24 & 15) <= 3 ? 0xFFFF : 0;
}

inline bool inProgram(u32 w) { const u32 region = w >> 20 & 15; return region == 0 || region > 4; }

inline std::vector<Patch> patches(const std::vector<u32> &code) {
    std::vector<Patch> out;
    int depth = 0;
    u32 known = 0;
    for (size_t i = 0; i < code.size(); i += length(code[i])) {
        const u32 w = code[i], op = w >> 28;
        if (i + length(w) > code.size()) break;
        if (op == 1 || op == 8 || (op == 12 && ((w >> 24 & 15) == 0 || (w >> 24 & 15) == 4))) depth++;
        if (op == 2 && (w >> 24 & 15) == 0 && depth) depth--;
        // Ein Register, das der Cheat vorher selbst füllt, macht die Adresse erst zur Laufzeit bekannt.
        if (op == 0 && inProgram(w) && !(known >> (w >> 16 & 15) & 1)) {
            const u8 width = w >> 24 & 15;
            const u64 value = width == 8 ? (u64)code[i + 2] << 32 | code[i + 3] : code[i + 2];
            out.push_back({(u64)(w & 0xFF) << 32 | code[i + 1], value, width, depth == 0});
        }
        known |= written(w);
    }
    return out;
}

// Eine Zahl in einem Cheat, die sich verstellen lässt.
struct Value {
    enum Type : u8 { Int, Float, Move, FloatMove, Add } type;
    u16 word;               // Stelle in Cheat::base
    u8 width;               // Bytes
};

inline float asFloat(u32 raw) { float f; memcpy(&f, &raw, 4); return f; }
inline u32 fromFloat(float f) { u32 raw; memcpy(&raw, &f, 4); return raw; }
// Runde Kommazahlen haben unten lauter Nullen, Programmbefehle praktisch nie.
inline bool looksFloat(u32 raw) { const u32 top = raw >> 24 & 0x7F; return top >= 0x3C && top <= 0x4E && !(raw & 0xFFF); }

// FMOV kennt nur 256 Werte zwischen 0,125 und 31.
inline double fmovValue(u32 word) {
    const u32 imm = word >> 13 & 0xFF;
    const int exponent = ((imm >> 4 & 7) ^ 4) - 3;
    const double value = (16 + (imm & 15)) / 16.0 * (exponent >= 0 ? 1 << exponent : 1.0 / (1 << -exponent));
    return imm & 0x80 ? -value : value;
}
inline u32 fmovNearest(u32 word, double wanted) {
    u32 best = word; double off = 1e9;
    for (u32 imm = 0; imm < 256; imm++) {
        const u32 now = (word & ~(0xFFu << 13)) | imm << 13;
        const double gap = fmovValue(now) > wanted ? fmovValue(now) - wanted : wanted - fmovValue(now);
        if (gap < off) { off = gap; best = now; }
    }
    return best;
}

template <typename IsCode> std::vector<Value> values(const std::vector<u32> &code, IsCode isCode) {
    std::vector<Value> out;
    const auto plain = [&](size_t word, u8 width) { out.push_back({width == 4 && looksFloat(code[word]) ? Value::Float : Value::Int, (u16)word, width}); };
    for (size_t i = 0; i < code.size(); i += length(code[i])) {
        const u32 w = code[i], op = w >> 28;
        const u8 width = w >> 24 & 15;
        if (i + length(w) > code.size()) break;
        if (op == 6) {
            if (width < 8) plain(i + 2, width);
            else { if (code[i + 1]) plain(i + 1, 4); plain(i + 2, 4); }
        } else if (op == 9 && (w >> 8 & 15) && (w >> 20 & 15) == 2) {      // Faktor
            plain(i + length(w) - 1, width == 8 ? 4 : width);
        } else if (op == 0) {
            const bool fixed = (w >> 16 & 15) == 0 && inProgram(w);
            if (!fixed || !isCode((u64)(w & 0xFF) << 32 | code[i + 1])) {
                if (width < 8) plain(i + 2, width);
                else { if (code[i + 2]) plain(i + 2, 4); plain(i + 3, 4); }
                continue;
            }
            for (size_t k = i + 2; k < i + length(w); k++) {
                const u32 x = code[k];
                if (width < 4) out.push_back({Value::Int, (u16)k, width});
                else if ((x & 0x7F800000) == 0x52800000) out.push_back({Value::Move, (u16)k, 4});
                else if ((x & 0xFFA01FE0) == 0x1E201000 || (x & 0xFFE01FE0) == 0x1E601000) out.push_back({Value::FloatMove, (u16)k, 4});
                else if ((x & 0x7F800000) == 0x11000000 && (x >> 10 & 0xFFF)) out.push_back({Value::Add, (u16)k, 4});
                else if (looksFloat(x) && (x >> 24) >= 0x3E && (x >> 24) <= 0x49) out.push_back({Value::Float, (u16)k, 4});
            }
        }
    }
    return out;
}

inline double decode(Value::Type type, u32 word) {
    switch (type) {
        case Value::Float: return asFloat(word);
        case Value::Move: return (double)((u64)(word >> 5 & 0xFFFF) << (word >> 21 & 1 ? 16 : 0));
        case Value::FloatMove: return fmovValue(word);
        case Value::Add: return (double)((word >> 10 & 0xFFF) << (word >> 22 & 1 ? 12 : 0));
        default: return word;
    }
}

inline double largest(const Value &value, u32 word) {
    switch (value.type) {
        case Value::Float: return 9'999'999;
        case Value::Move: return word >> 21 & 1 ? 65535.0 * 65536 : 65535;
        case Value::FloatMove: return 31;
        case Value::Add: return word >> 22 & 1 ? 4095.0 * 4096 : 4095;
        default: return value.width == 1 ? 255 : value.width == 2 ? 65535 : 4294967295.0;
    }
}

inline u32 encode(const Value &value, u32 word, double wanted) {
    wanted = std::clamp(wanted, 0.0, largest(value, word));
    switch (value.type) {
        case Value::Float: return fromFloat(wanted);
        case Value::Move: return (word & ~(0xFFFFu << 5)) | (u32)((u64)wanted >> (word >> 21 & 1 ? 16 : 0)) << 5;
        case Value::FloatMove: return fmovNearest(word, wanted);
        case Value::Add: return (word & ~(0xFFFu << 10)) | (u32)((u64)wanted >> (word >> 22 & 1 ? 12 : 0)) << 10;
        default: return (u32)(u64)wanted;
    }
}

inline std::string number(double value) {
    if (value == (double)(long long)value) return text("%lld", (long long)value);
    std::string out = text("%.3f", value);
    while (out.back() == '0') out.pop_back();
    std::replace(out.begin(), out.end(), '.', ',');
    return out;
}

// Tasten, auf die ein Cheat von sich aus wartet.
inline u32 builtInKeys(const std::vector<u32> &code) {
    for (size_t i = 0; i < code.size(); i += length(code[i])) {
        if (code[i] >> 28 == 8) return code[i] & 0x0FFFFFFF;
        if (code[i] >> 24 == 0xC4 && i + 2 < code.size()) return code[i + 2];
    }
    return 0;
}
inline bool usesKeys(const std::vector<u32> &code) { return builtInKeys(code) != 0; }

// Ziel eines Sprungbefehls, gerechnet ab Programmanfang.
inline bool jump(u64 at, u32 x, u64 &to) {
    if ((x & 0x7C000000) == 0x14000000) to = at + (s64)((s32)(x << 6) >> 6) * 4;
    else if ((x & 0xFF000010) == 0x54000000 || (x & 0x7E000000) == 0x34000000) to = at + (s64)((s32)(x << 8) >> 13) * 4;
    else return false;
    return true;
}

// Spielt einen Cheat einmal durch wie Atmosphère, ohne etwas zu schreiben.
struct Write { u64 address, value; u8 width; u16 word; bool exact; };
struct Trace { std::vector<Write> writes; bool keys = false, lost = false; };   // lost = ein Zeiger führte ins Leere

template <typename Memory> Trace trace(const std::vector<u32> &code, const DmntCheatProcessMetadata &meta, u64 held, Memory memory) {
    Trace out;
    u64 r[16]{}, saved[16]{};
    size_t top[16]{};
    u32 fromGame = 0;               // Register, deren Inhalt aus dem Spiel stammt
    const auto place = [&](u32 region, u64 offset) {
        return (region == 1 ? meta.heap_extents.base : region == 2 ? meta.alias_extents.base : region == 3 ? meta.address_space_extents.base
                : region == 4 ? 0 : meta.main_nso_extents.base) + offset;
    };
    const auto cut = [](u64 value, u32 width) { return width >= 8 ? value : value & ((1ull << width * 8) - 1); };
    const auto compare = [](u32 how, u64 a, u64 b) {
        return how == 1 ? a > b : how == 2 ? a >= b : how == 3 ? a < b : how == 4 ? a <= b : how == 5 ? a == b : how == 6 && a != b;
    };
    const auto read = [&](u64 address, u64 &value, u32 width) {
        const bool ok = memory(address, value, width);
        out.lost |= !ok;
        return ok;
    };
    const auto opens = [](u32 w) { const u32 op = w >> 28, t = w >> 24 & 15; return op == 1 || op == 8 || (op == 12 && (t == 0 || t == 4)); };
    size_t i = 0;
    // Bis zum passenden Ende oder, nach einer nicht erfüllten Bedingung, bis zum Else.
    const auto skip = [&](bool toElse) {
        for (int depth = 1; i < code.size() && depth;) {
            const u32 w = code[i];
            i += length(w);
            if (opens(w)) depth++;
            else if (w >> 28 == 2) { if ((w >> 24 & 15) != 1) depth--; else if (toElse && depth == 1) return; }
        }
    };
    for (size_t steps = 0; i < code.size() && steps < 20000 && out.writes.size() < 4000; steps++) {
        const size_t at = i;
        const u32 w = code[i], op = w >> 28, t = w >> 24 & 15, m = w >> 20 & 15, d = w >> 16 & 15, a = w >> 12 & 15, b = w >> 8 & 15, c = w >> 4 & 15, e = w & 15;
        const size_t n = length(w);
        if (i + n > code.size()) break;
        i += n;
        const u64 low = n > 1 ? code[at + 1] : 0, far = (u64)(w & 0xFF) << 32 | low, near = (u64)e << 32 | low;
        const auto number = [&](size_t from, u32 width) { return width == 8 ? (u64)code[from] << 32 | code[from + 1] : cut(code[from], width); };
        const auto wide = [&] { return (u64)code[at + 1] << 32 | code[at + 2]; };
        const auto store = [&](u64 address, u64 value, bool exact) { out.writes.push_back({address, cut(value, t), (u8)t, (u16)at, exact}); };
        switch (op) {
            case 0: store(place(m, far + r[d]), number(at + 2, t), true); break;
            case 1: { u64 now = 0; read(place(m, far + (a ? r[b] : 0)), now, t); if (!compare(d, now, number(at + 2, t))) skip(true); break; }
            case 2: if (t == 1) skip(false); break;
            case 3:
                if (!t) { r[d] = low; top[d] = i; }
                else if (--r[d]) i = top[d];
                break;
            case 4: r[d] = wide(); fromGame &= ~(1u << d); break;
            case 5: read(a == 1 ? r[d] + far : a == 2 ? r[b] + far : place(m, a == 3 ? r[b] + far : far), r[d], t); fromGame |= 1u << d; break;
            case 6: store(r[d] + (b ? r[c] : 0), wide(), true); if (a) r[d] += t; break;
            case 7: r[d] = cut(a == 0 ? r[d] + low : a == 1 ? r[d] - low : a == 2 ? r[d] * low : a == 3 ? r[d] << (low & 63) : a == 4 ? r[d] >> (low & 63) : r[d], t); break;
            case 8: out.keys = true; if ((held & (w & 0x0FFFFFFF)) != (w & 0x0FFFFFFF)) skip(true); break;
            case 9: {
                const u64 x = r[a], y = b ? number(at + 1, t) : r[c];
                const auto decimal = [&](auto how) -> u64 {
                    if (t == 4) return fromFloat(how(asFloat(x), asFloat(y)));
                    if (t != 8) return 0;
                    double p, q; memcpy(&p, &x, 8); memcpy(&q, &y, 8);
                    p = how(p, q); u64 raw; memcpy(&raw, &p, 8); return raw;
                };
                u64 z = 0;
                switch (m) {
                    case 0: z = x + y; break;
                    case 1: z = x - y; break;
                    case 2: z = x * y; break;
                    case 3: z = x << (y & 63); break;
                    case 4: z = x >> (y & 63); break;
                    case 5: z = x & y; break;
                    case 6: z = x | y; break;
                    case 7: z = ~x; break;
                    case 8: z = x ^ y; break;
                    case 9: z = x; break;
                    case 10: z = decimal([](auto p, auto q) { return p + q; }); break;
                    case 11: z = decimal([](auto p, auto q) { return p - q; }); break;
                    case 12: z = decimal([](auto p, auto q) { return p * q; }); break;
                    case 13: z = decimal([](auto p, auto q) { return p / q; }); break;
                }
                r[d] = cut(z, t);
                const bool mixed = (fromGame >> a & 1) || (!b && (fromGame >> c & 1));
                fromGame = (fromGame & ~(1u << d)) | (u32)mixed << d;
                break;
            }
            case 10:
                store(b == 1 ? r[d] + r[c] : b == 2 ? r[d] + near : b == 3 ? place(c, r[d]) : b == 4 ? place(c, near) : b == 5 ? place(c, r[d] + near) : r[d],
                      r[m], !(fromGame >> m & 1));
                if (a) r[d] += t;
                break;
            case 12:
                if (t == 0) {
                    u64 other = 0;
                    if (b == 4) other = number(at + 1, m);
                    else if (b == 5) other = cut(r[c], m);
                    else read(b == 0 ? place(c, near) : b == 1 ? place(c, r[e]) : b == 2 ? r[c] + near : r[c] + r[e], other, m);
                    if (!compare(d, cut(r[a], m), other)) skip(true);
                } else if (t == 1 || t == 2) {
                    for (u32 k = 0; k < 16; k++) {
                        if (t == 1 ? k != d : !(w >> k & 1)) continue;
                        const u32 what = t == 1 ? c : m, from = t == 1 ? b : k;
                        if (what == 3) r[k] = 0; else if (what == 2) saved[k] = 0; else if (what == 1) saved[k] = r[from]; else r[k] = saved[from];
                    }
                } else if (t == 4) { out.keys = true; const u64 mask = wide(); if ((held & mask) != mask) skip(true); }
                break;
            default: break;
        }
    }
    return out;
}

inline Trace trace(const std::vector<u32> &code, const DmntCheatProcessMetadata &meta, u64 held) {
    return trace(code, meta, held, [](u64 address, u64 &value, u32 width) { return R_SUCCEEDED(dmntchtReadCheatProcessMemory(address, &value, width)); });
}

enum class Effect : u8 { Off, Works, Partly, Overwritten, Key, Waiting, NoAddress };

class Game {
public:
    u64 title = 0, build = 0;
    std::string name, version;
    std::vector<std::string> groups, versions;
    std::vector<Cheat> cheats;
    size_t builds = 0;              // Spielversionen in der Datenbank
    bool running = false, known = false;
    DmntCheatProcessMetadata meta{};

    bool attach() {
        running = false;
        bool has = false;
        if (R_FAILED(dmntchtHasCheatProcess(&has)) || !has) {
            if (R_FAILED(dmntchtForceOpenCheatProcess())) return false;
            if (R_FAILED(dmntchtHasCheatProcess(&has)) || !has) return false;
        }
        DmntCheatProcessMetadata now{};
        if (R_FAILED(dmntchtGetCheatProcessMetadata(&now)) || now.title_id == 0) return false;
        u64 id;
        memcpy(&id, now.main_nso_build_id, 8);
        id = __builtin_bswap64(id);
        const bool same = now.process_id == meta.process_id && id == build && !cheats.empty();
        meta = now;
        running = true;
        if (!same) {
            title = now.title_id;
            build = id;
            load();
            readOriginals();
            readAdded();
            readChanges();
            sync();
            renew();
        } else sync();
        return true;
    }

    std::string cheatDir() const { return text(SD "/atmosphere/contents/%016lX/cheats/", title); }
    std::string cheatFile() const { return cheatDir() + text("%016lX.txt", build); }

    size_t count(int group) const {
        return std::count_if(cheats.begin(), cheats.end(), [&](const Cheat &c) { return c.group == group && c.role != Master; });
    }
    size_t active() const {
        return std::count_if(cheats.begin(), cheats.end(), [](const Cheat &c) { return c.on && c.role == Normal; });
    }

    // Leerer Text = hat geklappt, sonst der Grund für den Nutzer.
    std::string toggle(size_t index, bool on) {
        if (index >= cheats.size()) return "Cheat nicht gefunden";
        if (cheats[index].on == on) return {};
        std::string problem = on ? enable(index) : disable(index);
        dropBasics();
        save();
        return problem;
    }

    std::string allOff() {
        std::string problem;
        for (size_t i = 0; i < cheats.size(); i++)
            if (cheats[i].on && cheats[i].role == Normal)
                if (auto why = disable(i); !why.empty()) problem = why;
        dropBasics();
        save();
        return problem;
    }

    static bool remembers() { struct stat st; return stat(Settings, &st) != 0; }
    void remember(bool yes) {
        if (yes) remove(Settings); else writeFile(Settings, "1");
        if (running) save();
    }

    // Eigener Cheat aus der Werte-Suche.
    static constexpr const char *OwnName = "Eigener Wert";
    static std::vector<u32> fixedCheat(u64 offset, u32 value, u8 width) {
        return {(u32)width << 24 | (u32)(offset >> 32 & 0xFF), (u32)offset, value};
    }
    std::string addOwn(const std::string &title, std::vector<u32> code) {
        Cheat cheat;
        cheat.name = title;
        cheat.code = std::move(code);
        cheat.group = groupOf("Eigene");
        cheats.push_back(cheat);
        const auto problem = toggle(cheats.size() - 1, true);
        if (!problem.empty()) cheats.pop_back();
        return problem;
    }

    // --- Anpassen ---------------------------------------------------------
    static const std::vector<u32> &original(const Cheat &cheat) { return cheat.base.empty() ? cheat.code : cheat.base; }

    std::vector<Value> adjustable(const Cheat &cheat) const {
        return values(original(cheat), [&](u64 offset) { return offset + 4 <= meta.main_nso_extents.size && isCode(meta.main_nso_extents.base + offset); });
    }
    static u32 word(const Cheat &cheat, const Value &value) {
        const auto edit = cheat.edits.find(value.word);
        return edit != cheat.edits.end() ? edit->second : original(cheat)[value.word];
    }
    std::string setValue(size_t index, const Value &value, double wanted) {
        auto edits = cheats[index].edits;
        const u32 before = original(cheats[index])[value.word], fresh = encode(value, before, wanted);
        if (fresh == before) edits.erase(value.word); else edits[value.word] = fresh;
        return change(index, edits, cheats[index].keys);
    }
    std::string setKeys(size_t index, u32 keys) { return change(index, cheats[index].edits, keys); }
    std::string resetChanges(size_t index) { return change(index, {}, 0); }

    // Was an der Stelle gerade im Spiel steht, für Cheats, die einem Zeiger folgen.
    bool live(const Cheat &cheat, const Value &value, u32 &now) const {
        if (value.type > Value::Float) return false;
        const auto &code = original(cheat);
        for (const auto &write : trace(code, meta, ~0ull).writes)
            if (value.word > write.word && value.word < write.word + length(code[write.word])) {
                now = 0;
                // Bei acht Bytes steht das höhere Wort zuerst im Cheat.
                const bool high = write.width == 8 && value.word + 1u < write.word + length(code[write.word]);
                return R_SUCCEEDED(dmntchtReadCheatProcessMemory(write.address + (high ? 4 : 0), &now, value.width));
            }
        return false;
    }

    // Sieht im Spiel nach, ob ein eingeschalteter Cheat angekommen ist.
    Effect effect(size_t index) const {
        const Cheat &cheat = cheats[index];
        if (!cheat.on) return Effect::Off;
        const auto run = trace(cheat.code, meta, 0);
        if (run.writes.empty()) {
            if (run.keys && !trace(cheat.code, meta, ~0ull).writes.empty()) return Effect::Key;
            return run.lost ? Effect::NoAddress : run.keys ? Effect::Key : Effect::Waiting;
        }
        std::map<u64, Write> last;      // nur der letzte Wert je Adresse zählt
        for (const auto &write : run.writes) last.insert_or_assign(write.address, write);
        size_t there = 0, right = 0;
        for (const auto &[address, write] : last) {
            u64 now = 0;
            if (R_FAILED(dmntchtReadCheatProcessMemory(address, &now, write.width))) continue;
            there++;
            right += !write.exact || now == write.value;
        }
        return !there ? Effect::NoAddress : right == last.size() ? Effect::Works : right ? Effect::Partly : Effect::Overwritten;
    }

    bool isOwn(const Cheat &cheat) const { return cheat.group < groups.size() && groups[cheat.group] == "Eigene"; }

    void removeOwn(size_t index) {
        if (index >= cheats.size() || !isOwn(cheats[index])) return;
        if (cheats[index].slot > 0) dmntchtRemoveCheat(cheats[index].slot);
        cheats.erase(cheats.begin() + index);
        save();
    }

    // Übernimmt, was bei Atmosphère gerade geladen ist, auch aus fremden Dateien.
    void sync() {
        for (auto &cheat : cheats) { cheat.slot = -1; cheat.on = false; }
        u64 total = 0;
        if (R_FAILED(dmntchtGetCheatCount(&total)) || !total) return;
        auto entry = std::make_unique<DmntCheatEntry>();
        // Einzeln gelesen: Alle auf einmal wären 140 KB Arbeitsspeicher.
        for (u64 i = 0; i < total; i++) {
            u64 got = 0;
            if (R_FAILED(dmntchtGetCheats(entry.get(), 1, i, &got)) || got != 1) break;
            const auto &def = entry->definition;
            if (!def.num_opcodes || def.num_opcodes > MaxWords) continue;
            std::vector<u32> code(def.opcodes, def.opcodes + def.num_opcodes);
            const std::string label(def.readable_name, strnend(def.readable_name, sizeof(def.readable_name)));
            const auto same = [&](const Cheat &c) {
                return c.slot < 0 && c.code.size() >= code.size() && std::equal(code.begin(), code.end(), c.code.begin()) &&
                       std::all_of(c.code.begin() + code.size(), c.code.end(), [](u32 w) { return w == 0x20000000; });
            };
            // Ein selbst geänderter Cheat kann genauso aussehen wie ein anderer, dann entscheidet der Name.
            auto hit = std::find_if(cheats.begin(), cheats.end(), [&](const Cheat &c) { return c.name == label && same(c); });
            if (hit == cheats.end()) hit = std::find_if(cheats.begin(), cheats.end(), same);
            if (hit == cheats.end()) {
                Cheat own;
                own.name = label.empty() ? "Cheat" : label;
                own.code = std::move(code);
                own.group = groupOf(added.count(label) ? "Eigene" : "Aus Datei");
                own.role = entry->cheat_id == 0 ? Master : Normal;
                cheats.push_back(std::move(own));
                hit = cheats.end() - 1;
            }
            hit->slot = entry->cheat_id;
            hit->on = entry->enabled;
            if (hit->slot) hit->name = label.empty() ? hit->name : label;   // Atmosphère erkennt sie am Namen wieder
        }
    }

private:
    std::map<u64, u64> originals;       // Versatz im Programm -> ursprüngliche 4 Bytes
    std::set<std::string> replaced;     // geänderte Cheats, deren alte Fassung noch in der Datei steht
    std::set<std::string> added;        // Namen, die dieses Menü in die Datei geschrieben hat

    u8 groupOf(const char *label) {
        for (size_t i = 0; i < groups.size(); i++)
            if (groups[i] == label) return i;
        groups.push_back(label);
        return groups.size() - 1;
    }

    template <typename T> static bool get(FILE *file, u64 at, T &out) {
        return fseek(file, at, SEEK_SET) == 0 && fread(&out, sizeof(T), 1, file) == 1;
    }

    void load() {
        name.clear(); version.clear(); groups.clear(); versions.clear(); cheats.clear();
        builds = 0; known = false;
        struct Head { char magic[4]; u32 format, titles, builds, index, names, data, cheats; } head;
        struct __attribute__((packed)) Title { u64 id; u32 first; u16 count, name; u32 at; } row;
        struct __attribute__((packed)) Build { u64 title, id; u32 at, packed, size; u16 cheats; char version[12]; u16 zero; } entry, mine{};
        static_assert(sizeof(Title) == 20 && sizeof(Build) == 44);
        FILE *file = fopen(Database, "rb");
        if (!file) return;
        if (!get(file, 0, head) || memcmp(head.magic, "VCDB", 4) || head.format != 1) { fclose(file); return; }
        u32 low = 0, high = head.titles;
        bool found = false;
        while (low < high) {
            const u32 mid = (low + high) / 2;
            if (!get(file, sizeof(head) + (u64)mid * sizeof(row), row)) break;
            if (row.id == title) { found = true; break; }
            if (row.id < title) low = mid + 1; else high = mid;
        }
        if (found) {
            name.resize(row.name);
            if (row.name && (fseek(file, head.names + row.at, SEEK_SET) || fread(name.data(), 1, row.name, file) != row.name)) name.clear();
            builds = row.count;
            for (u32 i = 0; i < row.count; i++) {
                if (!get(file, head.index + (u64)(row.first + i) * sizeof(entry), entry)) break;
                entry.version[11] = 0;
                if (entry.id == build) { mine = entry; version = entry.version; }
                else if (entry.version[0]) versions.push_back(entry.version);
            }
        }
        if (mine.packed && mine.size < 2'000'000) {
            std::vector<u8> packed(mine.packed), raw(mine.size);
            uLongf size = raw.size();
            if (!fseek(file, head.data + mine.at, SEEK_SET) && fread(packed.data(), 1, packed.size(), file) == packed.size() &&
                uncompress(raw.data(), &size, packed.data(), packed.size()) == Z_OK && size == raw.size())
                known = parse(raw);
        }
        fclose(file);
    }

    bool parse(const std::vector<u8> &raw) {
        size_t at = 3;
        if (raw.size() < 3) return false;
        const u16 total = raw[0] | raw[1] << 8;
        for (u8 i = 0; i < raw[2]; i++) {
            if (at >= raw.size() || at + 1 + raw[at] > raw.size()) return false;
            groups.emplace_back((const char *)&raw[at + 1], raw[at]);
            at += 1 + raw[at];
        }
        cheats.reserve(total + 4);
        for (u16 i = 0; i < total; i++) {
            if (at + 5 > raw.size()) return false;
            Cheat cheat;
            cheat.role = raw[at]; cheat.group = raw[at + 1]; cheat.stored = true;
            const size_t label = raw[at + 2], words = raw[at + 3] | raw[at + 4] << 8;
            at += 5;
            if (words > MaxWords || at + label + words * 4 > raw.size()) return false;
            cheat.name.assign((const char *)&raw[at], label);
            cheat.code.resize(words);
            memcpy(cheat.code.data(), &raw[at + label], words * 4);
            at += label + words * 4;
            cheats.push_back(std::move(cheat));
        }
        for (u16 i = 0; i < total; i++) {
            if (at >= raw.size() || at + 1 + raw[at] * 2 > raw.size()) return false;
            for (u8 k = 0; k < raw[at]; k++) {
                const u16 need = raw[at + 1 + k * 2] | raw[at + 2 + k * 2] << 8;
                if (need >= total || cheats[need].role != Required) return false;
                cheats[i].needs.push_back(need);
            }
            at += 1 + raw[at] * 2;
        }
        return true;
    }

    size_t load_words() const {
        size_t words = 0;
        for (const auto &cheat : cheats) if (cheat.on) words += cheat.code.size();
        return words;
    }

    static DmntCheatDefinition definition(const Cheat &cheat) {
        DmntCheatDefinition def{};
        strncpy(def.readable_name, cheat.name.c_str(), sizeof(def.readable_name) - 1);
        def.num_opcodes = cheat.code.size();
        memcpy(def.opcodes, cheat.code.data(), cheat.code.size() * 4);
        return def;
    }

    // Grundlagen gehen aus, sobald kein eingeschalteter Cheat sie mehr braucht.
    void dropBasics() {
        std::set<u16> wanted;
        for (const auto &cheat : cheats) if (cheat.on) wanted.insert(cheat.needs.begin(), cheat.needs.end());
        for (size_t i = 0; i < cheats.size(); i++)
            if (cheats[i].role == Required && cheats[i].stored && cheats[i].on && !wanted.count(i)) disable(i);
    }

    // Cheats, die eine ältere Fassung der Datenbank eingeschaltet hat, durch die neue Fassung ersetzen.
    void renew() {
        if (added.empty()) return;
        u64 total = 0;
        if (R_FAILED(dmntchtGetCheatCount(&total))) return;
        auto entry = std::make_unique<DmntCheatEntry>();
        std::vector<u32> ours;
        std::vector<size_t> wanted;
        std::vector<Patch> past;
        bool outdated = false;
        for (u64 i = 0; i < total; i++) {
            u64 got = 0;
            if (R_FAILED(dmntchtGetCheats(entry.get(), 1, i, &got)) || got != 1) break;
            const auto &def = entry->definition;
            const std::string label(def.readable_name, strnend(def.readable_name, sizeof(def.readable_name)));
            if (entry->cheat_id ? !added.count(label) || label.starts_with(OwnName) : !added.count("{}")) continue;
            ours.push_back(entry->cheat_id);
            const std::vector<u32> code(def.opcodes, def.opcodes + std::min<size_t>(def.num_opcodes, MaxWords));
            auto hit = std::find_if(cheats.begin(), cheats.end(), [&](const Cheat &c) { return c.stored && c.name == label; });
            outdated |= hit == cheats.end() || hit->code != code;
            if (hit == cheats.end()) hit = std::find_if(cheats.begin(), cheats.end(), [&](const Cheat &c) { return c.stored && c.code == code; });
            if (hit != cheats.end() && hit->role == Normal && entry->enabled) wanted.push_back(hit - cheats.begin());
            const auto spots = patches(code);
            past.insert(past.end(), spots.begin(), spots.end());
        }
        if (!outdated) return;
        for (u32 id : ours) dmntchtRemoveCheat(id);
        std::erase_if(cheats, [&](const Cheat &c) { return !c.stored && c.slot >= 0 && std::count(ours.begin(), ours.end(), (u32)c.slot); });
        for (const auto &spot : past)
            for (u64 at = spot.offset & ~3ull; at < spot.offset + spot.width; at += 4)
                if (const auto old = originals.find(at); old != originals.end()) dmntchtWriteCheatProcessMemory(meta.main_nso_extents.base + at, &old->second, 4);
        sync();
        for (size_t index : wanted) enable(index);
        dropBasics();
        save();
    }

    static const char *strnend(const char *from, size_t most) { return std::find(from, from + most - 1, 0); }

    std::string change(size_t index, const std::map<u16, u32> &edits, u32 keys) {
        Cheat &cheat = cheats[index];
        const bool was = cheat.on;
        std::vector<u32> code;
        if (auto why = compose(cheat, edits, keys, code); !why.empty()) return why;
        if (was) if (auto why = disable(index); !why.empty() && cheats[index].on) return why;
        // Eine Fassung aus einer Datei gibt Atmosphère unter ihrer Nummer frei, die neue kommt dazu.
        if (cheat.slot > 0) { dmntchtRemoveCheat(cheat.slot); cheat.slot = -1; }
        if (cheat.base.empty()) cheat.base = cheat.code;
        cheat.edits = edits; cheat.keys = keys; cheat.code = std::move(code);
        if (edits.empty() && !keys) cheat.base.clear();
        replaced.insert(cheat.name);
        writeChanges();
        std::string problem;
        if (was) problem = enable(index);
        dropBasics();
        save();
        return problem;
    }

    std::string compose(const Cheat &cheat, const std::map<u16, u32> &edits, u32 keys, std::vector<u32> &out) {
        out = original(cheat);
        for (const auto &[at, value] : edits) if (at < out.size()) out[at] = value;
        if (!keys) return {};
        if (usesKeys(out)) return "Dieser Cheat hat schon eine Taste";
        // Beim Loslassen kommt der ursprüngliche Programmcode zurück.
        std::vector<u32> back;
        const auto spots = codeSpots(out);
        keepOriginals(spots);
        std::set<u64> done;
        for (const auto &spot : spots)
            for (u64 at = spot.offset & ~3ull; at < spot.offset + spot.width; at += 4)
                if (const auto old = originals.find(at); old != originals.end() && done.insert(at).second)
                    back.insert(back.end(), {0x04000000u | (u32)(at >> 32 & 0xFF), (u32)at, (u32)old->second});
        out.insert(out.begin(), 0x80000000u | (keys & 0x0FFFFFFF));
        if (!back.empty()) { out.push_back(0x21000000); out.insert(out.end(), back.begin(), back.end()); }
        out.push_back(0x20000000);
        return out.size() > MaxWords ? "Der Cheat ist zu lang für eine Taste" : "";
    }

    std::string changesFile() const { return text("%s/%016lX.eigen.txt", StateDir, build); }

    // Eine Zeile je Angabe: "=Name", danach "k Tasten" und "w Stelle Wert".
    void writeChanges() {
        std::string data;
        for (const auto &cheat : cheats) {
            if (cheat.edits.empty() && !cheat.keys) continue;
            data += "=" + cheat.name + "\n";
            if (cheat.keys) data += text("k %X\n", (unsigned)cheat.keys);
            for (const auto &[at, value] : cheat.edits) data += text("w %u %X\n", (unsigned)at, (unsigned)value);
        }
        if (data.empty()) remove(changesFile().c_str()); else writeFile(changesFile(), data);
    }

    void readChanges() {
        replaced.clear();
        const std::string data = readFile(changesFile());
        Cheat *cheat = nullptr;
        std::map<u16, u32> edits;
        u32 keys = 0;
        const auto apply = [&] {
            std::vector<u32> code;
            if (cheat && !edits.empty()) {
                // Nach einer neuen Datenbank kann an der Stelle etwas anderes stehen.
                const auto values = adjustable(*cheat);
                std::erase_if(edits, [&](const auto &edit) { return std::none_of(values.begin(), values.end(), [&](const Value &v) { return v.word == edit.first; }); });
            }
            if (cheat && (keys || !edits.empty()) && compose(*cheat, edits, keys, code).empty()) {
                cheat->base = cheat->code; cheat->code = std::move(code); cheat->edits = edits; cheat->keys = keys;
            }
            cheat = nullptr; edits.clear(); keys = 0;
        };
        for (size_t at = 0; at < data.size();) {
            const size_t end = std::min(data.find('\n', at), data.size());
            const std::string line = data.substr(at, end - at);
            at = end + 1;
            unsigned a, b;
            if (line[0] == '=') {
                apply();
                const auto hit = std::find_if(cheats.begin(), cheats.end(), [&](const Cheat &c) { return c.stored && c.name == line.substr(1); });
                if (hit != cheats.end()) cheat = &*hit;
            } else if (sscanf(line.c_str(), "k %x", &a) == 1) keys = a;
            else if (sscanf(line.c_str(), "w %u %x", &a, &b) == 2 && cheat && a < cheat->code.size()) edits[a] = b;
        }
        apply();
    }

    std::string enable(size_t index) {
        if (cheats[index].on) return {};
        const auto spots = patches(cheats[index].code);
        for (const auto &spot : spots)
            if (spot.offset + spot.width > meta.main_nso_extents.size) return "Passt nicht zu dieser Spielversion";
        if (cheats[index].role == Normal) {
            if (jumpsIntoNothing(index)) return "Diesem Cheat fehlt ein Teil, das Spiel würde abstürzen";
            // Zwei Cheats auf derselben Stelle würden sich gegenseitig überschreiben.
            const auto mine = footprint(index);
            for (size_t i = 0; i < cheats.size(); i++)
                if (i != index && cheats[i].on && cheats[i].role == Normal && clash(index, mine, i))
                    if (auto why = disable(i); !why.empty() && cheats[i].on) return why;
            dropBasics();
            for (u16 need : cheats[index].needs) if (auto why = enable(need); !why.empty()) return why;
        }
        Cheat &cheat = cheats[index];
        if (load_words() + cheat.code.size() > MaxProgram) return "Zu viele auf einmal, erst andere ausschalten";
        keepOriginals(codeSpots(cheat.code));
        auto def = definition(cheat);
        if (cheat.role == Master) {
            if (R_FAILED(dmntchtSetMasterCheat(&def))) return "Atmosphère lehnt den Cheat ab";
            cheat.slot = 0;
        } else if (cheat.slot > 0) {
            if (R_FAILED(dmntchtToggleCheat(cheat.slot))) return "Atmosphère lehnt den Cheat ab";
        } else {
            u32 slot = 0;
            // Cheat-Dateien im Spielordner belegen Plätze, auch wenn ihre Cheats aus sind.
            while (R_FAILED(dmntchtAddCheat(&def, true, &slot))) {
                auto idle = std::find_if(cheats.rbegin(), cheats.rend(), [](const Cheat &c) { return c.slot > 0 && !c.on; });
                if (idle == cheats.rend() || R_FAILED(dmntchtRemoveCheat(idle->slot))) return "Kein Platz mehr, erst andere ausschalten";
                idle->slot = -1;
            }
            cheat.slot = slot;
        }
        cheat.on = true;
        for (u16 need : cheat.needs) if (cheat.slot > 0 && cheats[need].slot > cheat.slot) return arrange();
        return {};
    }

    // Atmosphère arbeitet nach Nummern: Grundlagen müssen vor den Cheats stehen, die sie brauchen.
    std::string arrange() {
        std::vector<size_t> order;
        for (int role : {(int)Required, (int)Normal})
            for (size_t i = 0; i < cheats.size(); i++)
                if (cheats[i].on && cheats[i].slot > 0 && cheats[i].stored && cheats[i].role == role) order.push_back(i);
        for (size_t i : order) dmntchtRemoveCheat(cheats[i].slot);
        std::string problem;
        for (size_t i : order) {
            auto def = definition(cheats[i]);
            u32 slot = 0;
            if (R_SUCCEEDED(dmntchtAddCheat(&def, true, &slot))) cheats[i].slot = slot;
            else { cheats[i].slot = -1; cheats[i].on = false; problem = "Kein Platz mehr, erst andere ausschalten"; }
        }
        return problem;
    }

    // Byte -> Wert und Grundlage, aus der er stammt (-1 = aus dem Cheat selbst). Statt des Spiels
    // antwortet ein erfundener Speicher: Gleiche Zeigerwege enden so an derselben Stelle, auch
    // wenn der Spielstand noch nicht geladen ist.
    using Footprint = std::map<u64, std::pair<u8, int>>;
    Footprint footprint(size_t index) const {
        Footprint out;
        const auto put = [&](const Cheat &from, int source) {
            const auto run = trace(from.code, meta, 0, [](u64 address, u64 &value, u32) { value = (address * 0x9E3779B97F4A7C15ull >> 8 & ~0xFFFull) | 1ull << 60; return true; });
            for (const auto &write : run.writes)
                if (write.exact) for (u8 i = 0; i < write.width; i++) out[write.address + i] = {(u8)(write.value >> i * 8), source};
        };
        for (u16 need : cheats[index].needs) put(cheats[need], need);
        put(cheats[index], -1);
        return out;
    }

    bool clash(size_t a, const Footprint &mine, size_t b) const {
        const auto has = [&](size_t cheat, int need) { return need >= 0 && std::count(cheats[cheat].needs.begin(), cheats[cheat].needs.end(), need); };
        for (const auto &[at, theirs] : footprint(b)) {
            const auto own = mine.find(at);
            // Der eine darf überschreiben, was beide als gemeinsame Grundlage haben.
            if (own != mine.end() && own->second.first != theirs.first && !has(a, theirs.second) && !has(b, own->second.second)) return true;
        }
        return false;
    }

    // Springt der Cheat in Code, den er nicht mitbringt und der im Spiel nicht steht?
    bool jumpsIntoNothing(size_t index) const {
        std::set<u64> own;
        std::vector<Patch> spots = patches(cheats[index].code);
        for (u16 need : cheats[index].needs) { const auto more = patches(cheats[need].code); spots.insert(spots.end(), more.begin(), more.end()); }
        for (const auto &spot : spots) for (u64 at = spot.offset; at < spot.offset + spot.width; at += 4) own.insert(at);
        for (const auto &spot : spots) {
            if (spot.width < 4 || !isCode(meta.main_nso_extents.base + spot.offset)) continue;
            for (int half = 0; half < spot.width / 4; half++) {
                u64 to = 0;
                if (!jump(spot.offset + half * 4, spot.value >> half * 32, to) || own.count(to)) continue;
                u32 there = 0;
                if (to >= meta.main_nso_extents.size || R_FAILED(dmntchtReadCheatProcessMemory(meta.main_nso_extents.base + to, &there, 4)) || !there) return true;
            }
        }
        return false;
    }

    std::string disable(size_t index) {
        Cheat &cheat = cheats[index];
        if (!cheat.on) return {};
        if (cheat.role == Master) {
            if (!added.count("{}") && inFile(cheat.name)) return {};    // gehört zu einer fremden Datei
            if (R_FAILED(dmntchtRemoveCheat(0))) return "Atmosphère antwortet nicht";
            cheat.slot = -1;
        } else if (cheat.stored && (added.count(cheat.name) || !inFile(cheat.name))) {
            if (R_FAILED(dmntchtRemoveCheat(cheat.slot))) return "Atmosphère antwortet nicht";
            cheat.slot = -1;
        } else if (R_FAILED(dmntchtToggleCheat(cheat.slot))) {
            return "Atmosphère antwortet nicht";
        }
        cheat.on = false;
        return restore(index);
    }

    // --- ursprünglicher Programmcode, damit Ausschalten sofort wirkt -------
    bool isCode(u64 address) const {
        MemoryInfo info{};
        return R_SUCCEEDED(dmntchtQueryCheatProcessMemory(&info, address)) && (info.perm & Perm_X);
    }

    // Alle Stellen im Programmcode, die ein Cheat ändert, auch über berechnete Adressen.
    std::vector<Patch> codeSpots(const std::vector<u32> &code) const {
        auto out = patches(code);
        const size_t fixed = out.size();
        const auto &main = meta.main_nso_extents;
        for (const u64 held : {0ull, ~0ull})
            for (const auto &write : trace(code, meta, held).writes) {
                if (write.address < main.base || write.address - main.base >= main.size) continue;
                const u64 offset = write.address - main.base;
                const auto known = [&](const Patch &p) { return p.offset == offset && p.width == write.width; };
                if (std::none_of(out.begin(), out.begin() + fixed, known) && isCode(write.address)) out.push_back({offset, write.value, write.width, false});
            }
        return out;
    }

    std::string originalsFile() const { return text("%s/%016lX.org", StateDir, build); }

    void readOriginals() {
        originals.clear();
        const std::string data = readFile(originalsFile());
        for (size_t at = 0; at < data.size();) {
            unsigned long offset; unsigned value;
            if (sscanf(data.c_str() + at, "%lx %x", &offset, &value) == 2) originals[offset] = value;
            at = data.find('\n', at);
            if (at == std::string::npos) break;
            at++;
        }
    }

    void keepOriginals(const std::vector<Patch> &spots) {
        bool grown = false;
        for (const auto &spot : spots) {
            if (!isCode(meta.main_nso_extents.base + spot.offset)) continue;
            for (u64 at = spot.offset & ~3ull; at < spot.offset + spot.width; at += 4) {
                if (originals.count(at)) continue;
                u32 now = 0;
                if (R_FAILED(dmntchtReadCheatProcessMemory(meta.main_nso_extents.base + at, &now, 4))) continue;
                if (spot.width >= 4 && now == (u32)(spot.width == 8 && at == spot.offset + 4 ? spot.value >> 32 : spot.value)) continue; // schon verändert
                originals[at] = now;
                grown = true;
            }
        }
        if (!grown) return;
        std::string data;
        for (const auto &[at, value] : originals) data += text("%lX %08X\n", (unsigned long)at, (unsigned)value);
        writeFile(originalsFile(), data);
    }

    std::string restore(size_t index) {
        bool missing = false;
        const u64 base = meta.main_nso_extents.base;
        std::set<u64> shared;       // hier schreibt noch ein anderer eingeschalteter Cheat
        for (const auto &other : cheats)
            if (other.on) for (const auto &p : codeSpots(other.code)) for (u64 at = p.offset & ~3ull; at < p.offset + p.width; at += 4) shared.insert(at);
        for (const auto &spot : codeSpots(cheats[index].code)) {
            if (!isCode(base + spot.offset)) continue;
            for (u64 at = spot.offset & ~3ull; at < spot.offset + spot.width; at += 4) {
                if (shared.count(at)) continue;
                const auto old = originals.find(at);
                if (old == originals.end()) { missing = true; continue; }
                const u32 value = old->second;
                dmntchtWriteCheatProcessMemory(base + at, &value, 4);
            }
        }
        return missing ? "Aus nach einem Neustart des Spiels" : "";
    }

    // --- Merken: Atmosphère lädt die Datei beim nächsten Spielstart selbst --
    struct Chunk { std::string name, body; bool master; };

    static std::vector<Chunk> chunks(const std::string &data) {
        std::vector<Chunk> out;
        for (size_t at = 0; at < data.size();) {
            const size_t end = std::min(data.find('\n', at), data.size());
            std::string line = data.substr(at, end - at);
            at = end + 1;
            while (!line.empty() && isspace((unsigned char)line.back())) line.pop_back();
            const size_t first = line.find_first_not_of(" \t\r\xEF\xBB\xBF");
            if (first == std::string::npos) continue;
            line.erase(0, first);
            const char open = line[0];
            const size_t close = open == '[' ? line.find(']') : open == '{' ? line.find('}') : std::string::npos;
            if (close != std::string::npos) out.push_back({line.substr(1, close - 1), line.substr(close + 1), open == '{'});
            else if (!out.empty()) out.back().body += "\n" + line;
        }
        return out;
    }

    static std::string join(const std::vector<Chunk> &list) {
        std::string out;
        for (const auto &c : list)
            out += (c.master ? "{" : "[") + c.name + (c.master ? "}" : "]") + (c.body.empty() || c.body[0] == '\n' ? "" : "\n") + c.body + "\n\n";
        return out;
    }

    std::string addedFile() const { return text("%s/%016lX.neu.txt", StateDir, build); }

    void readAdded() {
        added.clear();
        const std::string data = readFile(addedFile());
        for (size_t at = 0; at < data.size();) {
            const size_t end = std::min(data.find('\n', at), data.size());
            if (end > at) added.insert(data.substr(at, end - at));
            at = end + 1;
        }
    }

    bool inFile(const std::string &label) const {
        for (const auto &c : chunks(readFile(cheatFile()))) if (c.name.substr(0, 63) == label) return true;
        return false;
    }

    static std::string body(const Cheat &cheat) {
        std::string out;
        for (size_t i = 0; i < cheat.code.size();) {
            const size_t n = std::min(length(cheat.code[i]), cheat.code.size() - i);
            out += "\n";
            for (size_t k = 0; k < n; k++) out += text(k ? " %08X" : "%08X", (unsigned)cheat.code[i + k]);
            i += n;
        }
        return out;
    }

    bool writeAll(std::vector<Chunk> &list, const std::set<std::string> &names) {
        const std::string data = join(list);
        if (data.size() > MaxFileSize || list.size() > MaxFileCheats) return false;
        if (list.empty()) remove(cheatFile().c_str());
        else if (data != readFile(cheatFile()) && !writeFile(cheatFile(), data)) return false;
        added = names;
        std::string marks;
        for (const auto &n : added) marks += n + "\n";
        if (marks.empty()) remove(addedFile().c_str()); else writeFile(addedFile(), marks);
        std::string toggles;
        for (const auto &c : list) {
            if (c.master) continue;
            const bool on = std::any_of(cheats.begin(), cheats.end(), [&](const Cheat &x) { return x.on && x.role != Master && x.name == c.name.substr(0, 63); });
            toggles += "[" + c.name + "]\n" + (on ? "true\n" : "false\n");
        }
        const std::string path = cheatDir() + "toggles.txt";
        if (toggles.empty()) remove(path.c_str()); else writeFile(path, toggles);
        return true;
    }

    void save() {
        auto list = chunks(readFile(cheatFile()));
        // Eigene Einträge neu aufbauen, fremde bleiben unangetastet.
        std::erase_if(list, [&](const Chunk &c) { return added.count(c.name) || (!c.master && replaced.count(c.name.substr(0, 63))) || (c.master && added.count("{}")); });
        replaced.clear();
        const bool keep = remembers();
        std::set<std::string> names;
        size_t at = 0;
        for (const auto &cheat : cheats) {
            if (!isOwn(cheat) && !(cheat.on && keep)) continue;
            const bool there = std::any_of(list.begin(), list.end(), [&](const Chunk &c) {
                return cheat.role == Master ? c.master : !c.master && c.name.substr(0, 63) == cheat.name; });
            if (there) continue;
            Chunk chunk{cheat.name, body(cheat), cheat.role == Master};
            names.insert(chunk.master ? "{}" : cheat.name);
            // Grundlagen gehören vor die Cheats, die darauf aufbauen.
            if (cheat.role != Normal) list.insert(list.begin() + at++, chunk); else list.push_back(chunk);
        }
        if (writeAll(list, names)) return;
        // Die Datei ist voll: ausgeschaltete Cheats, die auch in der Datenbank stehen, dürfen gehen.
        std::erase_if(list, [&](const Chunk &c) {
            return !c.master && !names.count(c.name) && std::any_of(cheats.begin(), cheats.end(), [&](const Cheat &x) {
                return x.stored && !x.on && x.name == c.name.substr(0, 63); });
        });
        writeAll(list, names);
    }
};

// --- Werte-Suche ------------------------------------------------------------
enum class Kind : u8 { Whole, Decimal, Short, Byte };
enum class Match : u8 { Equal, Bigger, Smaller, Same, Different };

struct Hit { u64 address; u32 value; u32 zero; };

class Search {
public:
    Kind kind = Kind::Whole;
    size_t hits = 0;
    bool busy = false, started = false, full = false;
    bool snapshot = false;                          // es gibt ein Abbild, aber noch keine Fundstellen
    static constexpr u64 MaxSnapshot = 1536ull << 20;   // passt auch auf FAT32
    static constexpr size_t MaxHits = 3'000'000;    // rund 48 MB auf der Karte
    static constexpr size_t Block = 128 * 1024;

    ~Search() { stop(); }

    u8 width() const { return kind == Kind::Short ? 2 : kind == Kind::Byte ? 1 : 4; }

    void begin(u32 wanted) { open(Match::Equal, wanted, true); }
    void refine(Match how, u32 wanted) { open(how, wanted, false); }
    // Für Balken ohne Zahl: ganzen Speicher festhalten und danach vergleichen.
    void beginUnknown() { open(Match::Equal, 0, true, true); }

    int percent() const { return total ? (int)(done * 100 / total) : 0; }

    // Arbeitet höchstens so lange wie angegeben, damit das Menü bedienbar bleibt.
    void step(u64 milliseconds) {
        if (!busy) return;
        const u64 stopAt = armGetSystemTick() + armNsToTicks(milliseconds * 1'000'000);
        while (busy && armGetSystemTick() < stopAt)
            if (!(taking ? take() : comparing ? compare() : first ? scan() : filter())) finish();
    }

    void stop() {
        if (busy) { finish(); reset(); }
    }

    void reset() {
        hits = 0; started = false; full = false; snapshot = false;
        remove(HitsFile);
        remove(SnapFile);
    }

    std::vector<Hit> list(size_t limit) const {
        std::vector<Hit> out(std::min(hits, limit));
        if (FILE *file = fopen(HitsFile, "rb")) {
            out.resize(fread(out.data(), sizeof(Hit), out.size(), file));
            fclose(file);
        } else out.clear();
        return out;
    }

    std::string show(u32 raw) const {
        if (kind == Kind::Decimal) { float f; memcpy(&f, &raw, 4); return text("%.2f", (double)f); }
        return text("%u", (unsigned)raw);
    }
    u32 encode(u32 number) const {
        if (kind != Kind::Decimal) return number;
        const float f = number; u32 raw; memcpy(&raw, &f, 4); return raw;
    }
    bool read(u64 address, u32 &value) const { value = 0; return R_SUCCEEDED(dmntchtReadCheatProcessMemory(address, &value, width())); }
    bool write(u64 address, u32 value) const {
        u64 ignored;
        const bool frozen = isFrozen(address);
        if (frozen) dmntchtDisableFrozenAddress(address);
        const bool ok = R_SUCCEEDED(dmntchtWriteCheatProcessMemory(address, &value, width()));
        if (frozen) dmntchtEnableFrozenAddress(address, width(), &ignored);
        return ok;
    }
    static bool isFrozen(u64 address) { DmntFrozenAddressEntry entry; return R_SUCCEEDED(dmntchtGetFrozenAddress(&entry, address)); }
    bool freeze(u64 address, bool on) const {
        u64 value;
        return R_SUCCEEDED(on ? dmntchtEnableFrozenAddress(address, width(), &value) : dmntchtDisableFrozenAddress(address));
    }

private:
    struct Region { u64 base, size; };
    std::vector<Region> regions;
    std::vector<u8> memory;
    std::vector<Hit> pending, batch;
    FILE *out = nullptr, *in = nullptr;
    Match how = Match::Equal;
    u32 wanted = 0;
    bool first = true;
    u64 done = 0, total = 0, offset = 0;
    size_t region = 0, position = 0;
    std::string fresh = std::string(HitsFile) + ".neu";

    bool taking = false, comparing = false;
    std::vector<u8> older;

    bool take() {
        if (region >= regions.size()) return false;
        const auto &r = regions[region];
        const size_t size = std::min<u64>(Block, r.size - offset);
        if (R_FAILED(dmntchtReadCheatProcessMemory(r.base + offset, memory.data(), size))) std::fill(memory.begin(), memory.end(), 0);
        if (fwrite(memory.data(), 1, size, out) != size) { full = true; return false; }     // Karte voll
        return advance(r, size);
    }

    bool compare() {
        if (region >= regions.size() || full) return false;
        const auto &r = regions[region];
        const size_t size = std::min<u64>(Block, r.size - offset);
        if (fread(older.data(), 1, size, in) != size) return false;
        if (R_SUCCEEDED(dmntchtReadCheatProcessMemory(r.base + offset, memory.data(), size))) {
            const u8 w = width();
            for (size_t i = 0; i + w <= size; i += w) {
                u32 now = 0, before = 0;
                memcpy(&now, &memory[i], w); memcpy(&before, &older[i], w);
                if (plausible(now) && plausible(before) && matches(now, before)) push(r.base + offset + i, now);
            }
        }
        return advance(r, size);
    }

    // Kommazahlen außerhalb jeder Spielgröße sind in Wahrheit etwas anderes.
    bool plausible(u32 raw) const {
        if (kind != Kind::Decimal) return true;
        const float f = asFloat(raw);
        return f == 0 || (f > 0.0001f && f < 1e7f);
    }

    bool advance(const Region &r, size_t size) {
        done += size; offset += size;
        if (offset >= r.size) { offset = 0; region++; }
        return true;
    }

    void open(Match match, u32 value, bool fromScratch, bool unknown = false) {
        if (busy) return;
        how = match; wanted = value;
        comparing = !fromScratch && snapshot;
        taking = unknown;
        first = fromScratch || !started;
        done = offset = 0; region = position = 0;
        pending.clear(); batch.clear();
        if (!comparing) regions.clear();
        makeParents(fresh);
        out = fopen(taking ? SnapFile : fresh.c_str(), "wb");
        if (!out) return;
        if (comparing) {
            full = false;
            in = fopen(SnapFile, "rb");
            if (!in) { fclose(out); out = nullptr; return; }
            older.resize(Block);
        } else if (first) {
            full = false;
            total = 0;
            for (u64 at = 0;;) {
                MemoryInfo info{};
                if (R_FAILED(dmntchtQueryCheatProcessMemory(&info, at)) || !info.size) break;
                const u32 type = info.type & 0xFF;
                if ((info.perm & Perm_Rw) == Perm_Rw && (type == MemType_Heap || type == MemType_CodeMutable || type == MemType_ModuleCodeMutable)) {
                    const u64 size = unknown ? std::min<u64>(info.size, MaxSnapshot - total) : info.size;
                    if (size) regions.push_back({info.addr, size});
                    total += size;
                }
                if (info.addr + info.size <= at) break;
                at = info.addr + info.size;
            }
        } else {
            total = hits;
            in = fopen(HitsFile, "rb");
            if (!in) { fclose(out); out = nullptr; return; }
        }
        hits = 0;
        memory.resize(Block);
        busy = true;
        dmntchtPauseCheatProcess();
    }

    bool matches(u32 now) const {
        if (kind == Kind::Decimal) {
            float f; memcpy(&f, &now, 4);
            // Spiele zeigen 57 an, wenn 56,8 oder 57,3 gespeichert ist.
            return f > (float)wanted - 1.0f && f < (float)wanted + 1.0f && (wanted || now);
        }
        return now == wanted;
    }

    bool matches(u32 now, u32 before) const {
        if (how == Match::Equal) return matches(now);
        if (how == Match::Same) return now == before;
        if (how == Match::Different) return now != before;
        if (kind == Kind::Decimal) {
            float a, b; memcpy(&a, &now, 4); memcpy(&b, &before, 4);
            return how == Match::Bigger ? a > b : a < b;
        }
        return how == Match::Bigger ? now > before : now < before;
    }

    void push(u64 address, u32 value) {
        if (hits >= MaxHits) { full = true; return; }
        pending.push_back({address, value, 0});
        hits++;
        if (pending.size() >= 2048) flush();
    }

    void flush() {
        if (!pending.empty() && fwrite(pending.data(), sizeof(Hit), pending.size(), out) != pending.size()) full = true;
        pending.clear();
    }

    bool scan() {
        if (region >= regions.size() || full) return false;
        const auto &r = regions[region];
        const size_t size = std::min<u64>(Block, r.size - offset);
        if (R_SUCCEEDED(dmntchtReadCheatProcessMemory(r.base + offset, memory.data(), size))) {
            const u8 w = width();
            for (size_t i = 0; i + w <= size; i += w) {
                u32 now = 0;
                memcpy(&now, &memory[i], w);
                if (matches(now)) push(r.base + offset + i, now);
            }
        }
        return advance(r, size);
    }

    bool filter() {
        if (position >= batch.size()) {
            batch.resize(1024);
            batch.resize(fread(batch.data(), sizeof(Hit), batch.size(), in));
            position = 0;
            if (batch.empty()) return false;
        }
        // Nah beieinander liegende Adressen mit einem Zugriff lesen.
        const u64 base = batch[position].address;
        size_t last = position;
        while (last + 1 < batch.size() && batch[last + 1].address + 4 <= base + Block && batch[last + 1].address - batch[last].address < 4096) last++;
        const size_t size = batch[last].address + width() - base;
        const bool ok = R_SUCCEEDED(dmntchtReadCheatProcessMemory(base, memory.data(), size));
        for (; position <= last; position++) {
            u32 now = 0;
            if (ok) memcpy(&now, &memory[batch[position].address - base], width());
            if (ok && matches(now, batch[position].value)) push(batch[position].address, now);
            done++;
        }
        return true;
    }

    void finish() {
        flush();
        const bool ok = fclose(out) == 0;
        out = nullptr;
        if (in) { fclose(in); in = nullptr; }
        std::vector<u8>().swap(older);
        if (taking) {
            taking = false; busy = false;
            std::vector<u8>().swap(memory);
            snapshot = ok && !full && done > 0;
            started = false; hits = 0;
            if (!snapshot) remove(SnapFile);
            dmntchtResumeCheatProcess();
            return;
        }
        if (comparing) { comparing = false; snapshot = false; remove(SnapFile); }
        remove(HitsFile);
        if (!ok || rename(fresh.c_str(), HitsFile)) hits = 0;
        std::vector<u8>().swap(memory);
        busy = false;
        started = true;
        dmntchtResumeCheatProcess();
    }
};

// --- Zeiger-Suche -------------------------------------------------------------
// Werte im Heap liegen nach jedem Start woanders. Gesucht ist ein fester Weg dorthin:
// eine Adresse im Programm, von der aus Zeiger zum Wert führen.
struct Path { u64 main; std::vector<u32> offsets; };       // letzter Versatz führt zum Wert

class PointerSearch {
public:
    static constexpr u32 Reach = 0x800;         // so weit darf ein Zeiger vor dem Ziel liegen
    static constexpr size_t MaxDepth = 4, MaxTargets = 3000, MaxPaths = 20, Block = 128 * 1024;
    std::vector<Path> paths;
    bool busy = false;

    ~PointerSearch() { stop(); }

    void begin(const DmntCheatProcessMetadata &from, u64 address) {
        if (busy) return;
        meta = from; paths.clear(); nodes.clear(); regions.clear(); total = done = 0;
        nodes.push_back({address, -1, 0});
        level = {0};
        for (u64 at = 0;;) {
            MemoryInfo info{};
            if (R_FAILED(dmntchtQueryCheatProcessMemory(&info, at)) || !info.size) break;
            const u32 type = info.type & 0xFF;
            if ((info.perm & Perm_Rw) == Perm_Rw && (type == MemType_Heap || type == MemType_CodeMutable)) { regions.push_back({info.addr, info.size}); total += info.size; }
            if (info.addr + info.size <= at) break;
            at = info.addr + info.size;
        }
        memory.resize(Block);
        depth = 0; busy = true;
        dmntchtPauseCheatProcess();
        prepare();
    }

    int percent() const { return total ? (int)((done + depth * total) * 100 / (total * MaxDepth)) : 0; }

    void step(u64 milliseconds) {
        if (!busy) return;
        const u64 stopAt = armGetSystemTick() + armNsToTicks(milliseconds * 1'000'000);
        while (busy && armGetSystemTick() < stopAt) if (!work()) stop();
    }

    void stop() {
        if (!busy) return;
        busy = false;
        std::vector<u64>().swap(memory);
        nodes.clear(); next.clear(); sorted.clear();
        std::stable_sort(paths.begin(), paths.end(), [](const Path &a, const Path &b) { return a.offsets.size() < b.offsets.size(); });
        dmntchtResumeCheatProcess();
    }

    static std::vector<u32> cheat(const Path &path, u32 value, u8 width) {
        std::vector<u32> code = {0x580F0000u | (u32)(path.main >> 32 & 0xFF), (u32)path.main};
        for (size_t i = 0; i + 1 < path.offsets.size(); i++) code.insert(code.end(), {0x580F1000, path.offsets[i]});
        code.insert(code.end(), {0x780F0000, path.offsets.back(), 0x600F0000u | (u32)width << 24, 0, value});
        return code;
    }

    static std::string show(const Path &path) {
        std::string out = text("main+%lX", (unsigned long)path.main);
        for (u32 offset : path.offsets) out += text(" +%X", (unsigned)offset);
        return out;
    }

private:
    struct Node { u64 address; int next; u32 offset; };     // von hier mit offset weiter zu next
    struct Region { u64 base, size; };
    DmntCheatProcessMetadata meta{};
    std::vector<Node> nodes;
    std::vector<int> level, next;
    std::vector<std::pair<u64, int>> sorted;
    std::vector<Region> regions;
    std::vector<u64> memory;
    size_t region = 0, depth = 0;
    u64 offset = 0, total = 0, done = 0;

    void prepare() {
        sorted.clear(); next.clear();
        for (int n : level) sorted.emplace_back(nodes[n].address, n);
        std::sort(sorted.begin(), sorted.end());
        region = 0; offset = 0; done = 0;
    }

    bool work() {
        if (paths.size() >= MaxPaths) return false;
        if (region >= regions.size()) {
            // Kürzere Wege überstehen einen Neustart eher, deshalb reicht die erste Ebene mit Treffern.
            if (!paths.empty() || ++depth >= MaxDepth || next.empty()) return false;
            level = next;
            prepare();
            return true;
        }
        const auto &r = regions[region];
        const size_t size = std::min<u64>(Block, r.size - offset);
        if (R_SUCCEEDED(dmntchtReadCheatProcessMemory(r.base + offset, memory.data(), size))) {
            const u64 low = sorted.front().first - Reach, high = sorted.back().first;
            for (size_t i = 0; i < size / 8; i++) {
                const u64 pointer = memory[i];
                if (pointer < low || pointer > high || pointer & 3) continue;
                const auto hit = std::lower_bound(sorted.begin(), sorted.end(), std::make_pair(pointer, -1));
                if (hit == sorted.end() || hit->first - pointer > Reach) continue;
                found(r.base + offset + i * 8, hit->second, hit->first - pointer);
            }
        }
        done += size; offset += size;
        if (offset >= r.size) { offset = 0; region++; }
        return true;
    }

    void found(u64 address, int target, u32 gap) {
        const auto &main = meta.main_nso_extents;
        if (address >= main.base && address < main.base + main.size) {
            if (paths.size() >= MaxPaths) return;
            Path path{address - main.base, {gap}};
            for (int n = target; nodes[n].next >= 0; n = nodes[n].next) path.offsets.push_back(nodes[n].offset);
            paths.push_back(std::move(path));
        } else if (next.size() < MaxTargets) {
            nodes.push_back({address, target, gap});
            next.push_back(nodes.size() - 1);
        }
    }
};

} // namespace kern
