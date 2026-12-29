// Lässt die Datenbank durch die echte Cheat-Engine von Atmosphère laufen.
#include <cassert>
#include <iostream>
#include <sys/resource.h>
#include <unordered_map>
#include "../source/kern.hpp"
#include "dmnt_cheat_vm.hpp"
using namespace kern;
namespace ams_ = ams::dmnt::cheat;

// Ein erfundenes Spiel: Im Programm steht überall Code, in den Daten überall ein gültiger Zeiger.
static constexpr u64 Main = 0x8000000, Data = 0x6000000, MainSize = 0x20000000, Heap = 0x2000000000, HeapSize = 0x200000000, Alias = 0x5000000000;
static std::unordered_map<u64, u8> changed;
static u64 held; static std::vector<Write> seen; static DmntCheatProcessMetadata meta; static DmntCheatEntry slots[0x80]; static size_t slotEnd;
static bool mapped(u64 a, size_t n) { const auto in = [&](u64 from, u64 size) { return a >= from && a - from <= size - n; }; return in(Main, MainSize) || in(Heap, HeapSize) || in(Alias, HeapSize); }
static bool isText(u64 a) { return a >= Main && a < Main + Data; }
static std::set<u64> pointers;          // Stellen im Programm, an denen die Cheats dieses Stands Zeiger lesen
static std::set<u64> selfs;             // davon die, die auf das Programm selbst zeigen
static u8 fresh(u64 a) {
    if (isText(a) && !pointers.count(a & ~7ull)) return 0xB9400108u >> (a & 3) * 8;
    if (selfs.count(a & ~7ull)) return Main >> (a & 7) * 8;
    const u64 word = a & ~7ull, pointer = Heap + ((word * 0x9E3779B97F4A7C15ull >> 20) % (HeapSize / 2) & ~15ull);
    return pointer >> (a & 7) * 8;
}
static u8 byte(u64 a) { const auto hit = changed.find(a); return hit == changed.end() ? fresh(a) : hit->second; }
static size_t work;                     // Speicherzugriffe eines Durchlaufs, eine Endlosschleife fällt so auf
struct Endless {};
static void count() { if (++work > 5'000'000) throw Endless(); }
static Result get(u64 a, void *out, size_t n) { if (!mapped(a, n)) return 1; for (size_t i = 0; i < n; i++) ((u8 *)out)[i] = byte(a + i); return 0; }
static Result put(u64 a, const void *in, size_t n) { if (!mapped(a, n)) return 1; for (size_t i = 0; i < n; i++) changed[a + i] = ((const u8 *)in)[i]; return 0; }

Result ams::hid::GetKeysHeld(u64 *out) { *out = held; return 0; }
namespace ams::dmnt::cheat::impl {
    Result ReadCheatProcessMemoryUnsafe(u64 a, void *o, size_t n) { count(); return get(a, o, n); }
    Result WriteCheatProcessMemoryUnsafe(u64 a, void *d, size_t n) { count(); if (seen.size() > 100'000) return 0; u64 v = 0; memcpy(&v, d, n); seen.push_back({a, v, (u8)n, 0, true}); return put(a, d, n); }
    Result PauseCheatProcessUnsafe() { return 0; }
    Result ResumeCheatProcessUnsafe() { return 0; }
}
extern "C" {
Result dmntchtHasCheatProcess(bool *o) { *o = true; return 0; }
Result dmntchtForceOpenCheatProcess() { return 0; }
Result dmntchtGetCheatProcessMetadata(DmntCheatProcessMetadata *o) { *o = meta; return 0; }
Result dmntchtReadCheatProcessMemory(u64 a, void *b, size_t n) { return get(a, b, n); }
Result dmntchtWriteCheatProcessMemory(u64 a, const void *b, size_t n) { return put(a, b, n); }
Result dmntchtQueryCheatProcessMemory(MemoryInfo *i, u64 a) { *i = {a & ~0xFFFull, 0x1000, isText(a) ? 3u : 4u, 0, isText(a) ? 5u : 3u}; return 0; }
Result dmntchtPauseCheatProcess() { return 0; }
Result dmntchtResumeCheatProcess() { return 0; }
Result dmntchtGetCheatCount(u64 *o) { *o = 0; for (size_t i = 0; i < slotEnd; i++) *o += slots[i].definition.num_opcodes != 0; return 0; }
Result dmntchtGetCheats(DmntCheatEntry *b, u64 m, u64 off, u64 *o) { *o = 0; u64 n = 0; for (size_t i = 0; i < slotEnd; i++) if (slots[i].definition.num_opcodes) { if (n++ < off) continue; if (*o < m) b[(*o)++] = slots[i]; } return 0; }
Result dmntchtToggleCheat(u32 i) { slots[i].enabled ^= 1; return 0; }
Result dmntchtAddCheat(DmntCheatDefinition *c, bool e, u32 *o) { if (!c->num_opcodes || c->num_opcodes > 0x100) { std::cerr << "Cheat ohne gültige Länge\n"; abort(); } for (u32 i = 1; i < 128; i++) if (!slots[i].definition.num_opcodes) { slots[i].enabled = e; slots[i].cheat_id = i; slots[i].definition = *c; *o = i; slotEnd = std::max<size_t>(slotEnd, i + 1); return 0; } return 1; }
Result dmntchtRemoveCheat(u32 i) { slots[i].enabled = false; slots[i].definition.num_opcodes = 0; return 0; }
Result dmntchtSetMasterCheat(DmntCheatDefinition *c) { slots[0] = {true, 0, *c}; slotEnd = std::max<size_t>(slotEnd, 1); return 0; }
Result dmntchtGetFrozenAddress(DmntFrozenAddressEntry *, u64) { return 1; }
Result dmntchtEnableFrozenAddress(u64, u64, u64 *) { return 1; }
Result dmntchtDisableFrozenAddress(u64) { return 1; }
}
static_assert(sizeof(DmntCheatEntry) == sizeof(ams_::CheatEntry) && sizeof(DmntCheatProcessMetadata) == sizeof(ams_::CheatProcessMetadata));

static ams_::impl::CheatVirtualMachine machine;
static bool run() { seen.clear(); if (!machine.LoadProgram((const ams_::CheatEntry *)slots, slotEnd)) return false; work = 0; machine.Execute((const ams_::CheatProcessMetadata *)&meta); return true; }
static void empty() { for (size_t i = 0; i < slotEnd; i++) { slots[i].enabled = false; slots[i].definition.num_opcodes = 0; } slotEnd = 0; changed.clear(); }
static bool same(const Write &a, const Write &b) { return a.address == b.address && a.value == b.value && a.width == b.width; }

int main(int argc, char **argv) {
    FILE *f = fopen(Database, "rb"); assert(f); u32 h[8]; assert(fread(h, 4, 8, f) == 8); std::vector<u8> index(h[3] * 44ull);
    fseek(f, h[4], SEEK_SET); assert(fread(index.data(), 1, index.size(), f) == index.size()); fclose(f);
    const u32 part = argc > 1 ? atoi(argv[1]) : 0, parts = argc > 2 ? atoi(argv[2]) : 1;
    size_t all = 0, effective = 0, keyed = 0, idle = 0, works = 0, partly = 0, refused = 0, together = 0, disturbed = 0, bad = 0;
    std::map<std::string, size_t> reasons;
    const auto report = [&](const Game &g, const std::string &name, const char *what) { if (bad++ < 12) std::cout << text("%016lX %016lX ", g.title, g.build) << name << ": " << what << "\n"; };
    meta.main_nso_extents = {Main, MainSize}; meta.heap_extents = {Heap, HeapSize}; meta.alias_extents = {Alias, HeapSize}; meta.address_space_extents = {Main, ~0ull >> 24};
    for (u32 i = part; i < h[3]; i += parts) {
        u64 build; memcpy(&meta.title_id, &index[i * 44], 8); memcpy(&build, &index[i * 44 + 8], 8); build = __builtin_bswap64(build); memcpy(meta.main_nso_build_id, &build, 8); meta.process_id++;
        empty(); pointers.clear(); Game g; assert(g.attach() && g.known);
        for (auto &c : g.cheats) for (size_t k = 0; k < c.code.size(); k += length(c.code[k])) if (c.code[k] >> 28 == 5 && !(c.code[k] >> 20 & 15) && !(c.code[k] >> 12 & 15)) pointers.insert((Main + ((u64)(c.code[k] & 0xFF) << 32) + c.code[k + 1]) & ~7ull);
        selfs.clear();
        for (auto &c : g.cheats) if (c.code.size() > 4 && c.code[0] >> 16 == 0x580F && c.code[2] >> 16 == 0x400B) selfs.insert((Main + ((u64)(c.code[0] & 0xFF) << 32) + c.code[1]) & ~7ull);
        // 1. Jeder Cheat für sich: Das Menü muss genau das vorhersagen, was Atmosphère schreibt.
        for (auto &c : g.cheats) {
            if (c.role != Normal) continue;
            all++;
            bool wrote = false;
            for (const u64 keys : {0ull, 0x0FFFFFFFull}) {
                empty(); held = keys;
                u32 id; const auto add = [&](const Cheat &x) { DmntCheatDefinition d{}; d.num_opcodes = x.code.size(); memcpy(d.opcodes, x.code.data(), x.code.size() * 4); assert(!dmntchtAddCheat(&d, true, &id)); };
                for (u16 n : c.needs) add(g.cheats[n]);
                if (!run()) { report(g, c.name, "zu lang"); break; }
                const size_t before = seen.size(); const auto kept = changed;
                changed.clear(); add(c);
                try { assert(run()); } catch (Endless) { report(g, c.name, "endet nie"); break; }
                const std::vector<Write> full = seen;
                changed = kept;
                // trace liest den Speicher, wie er vor dem Cheat war. Liest ein Cheat eigene Werte wieder, darf es abweichen.
                const auto guess = trace(c.code, meta, keys).writes;
                bool equal = full.size() - before == guess.size();
                for (size_t k = 0; equal && k < guess.size(); k++) equal = same(full[before + k], guess[k]) || !guess[k].exact;
                if (!equal && guess.size() < 4000) {
                    std::set<u64> touched; for (size_t k = before; k < full.size(); k++) touched.insert(full[k].address);
                    reasons[full.size() - before == guess.size() ? "liest eigene Werte" : "andere Zahl an Schreibzugriffen"]++;
                }
                wrote |= !guess.empty(); if (!keys && guess.empty() && usesKeys(c.code)) keyed++;
            }
            effective += wrote; idle += !wrote;
        }
        // 2. Mehrere zusammen, so wie im Menü eingeschaltet: Keiner darf einem anderen die Adresse verstellen.
        empty(); g.sync(); held = 0x0FFFFFFF;
        std::vector<size_t> pick; for (size_t k = 0; k < g.cheats.size(); k++) if (g.cheats[k].role == Normal) pick.push_back(k);
        for (size_t k = 0; k < pick.size(); k += 1 + pick.size() / 8) if (auto why = g.toggle(pick[k], true); !why.empty()) { refused++; reasons["abgelehnt: " + why]++; }
        for (auto &c : g.cheats) if (c.on) for (u16 n : c.needs) if (!g.cheats[n].on || g.cheats[n].slot > c.slot) report(g, c.name, "Grundlage fehlt oder steht dahinter");
        std::vector<std::pair<size_t, std::vector<Write>>> alone; for (size_t k = 0; k < g.cheats.size(); k++) if (g.cheats[k].on) alone.emplace_back(k, trace(g.cheats[k].code, meta, held).writes);
        if (!run()) report(g, "", "Programm zu lang");
        for (int again = 0; again < 2; again++) run();
        std::set<u64> touched; for (const auto &w : seen) touched.insert(w.address);
        for (auto &[k, writes] : alone) if (g.cheats[k].role == Normal) {
            together++; size_t there = 0; for (const auto &w : writes) there += touched.count(w.address) || !mapped(w.address, w.width);
            if (there != writes.size() && ++disturbed <= 5) std::cout << text("%016lX %016lX ", g.title, g.build) << g.cheats[k].name << ": " << there << " von " << writes.size() << "\n";
        }
        held = 0; run(); run();
        for (auto &[k, writes] : alone) if (g.cheats[k].role == Normal) { const auto e = g.effect(k); works += e == Effect::Works; partly += e == Effect::Partly || e == Effect::Overwritten; if (getenv("ZEIG") && (e == Effect::Partly || e == Effect::Overwritten)) std::cout << text("%016lX %016lX %d ", g.title, g.build, (int)e) << g.cheats[k].name << "\n"; reasons[text("Anzeige %d", (int)e)]++; }
        std::set<u64> moving;       // über ein Register berechnete Ziele liegen in Daten, nicht im Programmcode
        for (auto &[k, writes] : alone) { std::set<u64> fixed; for (auto &p : patches(g.cheats[k].code)) fixed.insert(Main + p.offset); for (auto &w : writes) if (!fixed.count(w.address) && (selfs.empty() || g.cheats[k].code[2] >> 16 != 0x400B)) for (u8 n = 0; n < w.width; n++) moving.insert(w.address + n); }
        // 3. Alles aus: Der Programmcode ist wieder wie vorher.
        g.allOff(); for (auto &c : g.cheats) if (c.on) report(g, c.name, "noch an");
        run(); if (!seen.empty()) report(g, "", "schreibt noch");
        for (auto &[a, v] : changed) if (isText(a) && v != fresh(a) && !moving.count(a)) { report(g, "", text("Rest im Programm bei %lX", a - Main).c_str()); break; }
    }
    std::cout << "Engine: " << all << " Cheats, " << effective << " schreiben etwas, " << idle << " nie, " << keyed << " warten auf Tasten. Zusammen " << together << ", gestört " << disturbed << ", Anzeige wirkt " << works << ", teilweise " << partly << ", Fehler " << bad << "\n";
    for (auto &[why, n] : reasons) std::cout << "  " << n << " " << why << "\n";
    if (getenv("ZEIG")) { rusage u; getrusage(RUSAGE_SELF, &u); std::cout << u.ru_maxrss / 1024 << " MB: \n"; }
    return bad || disturbed * 200 > together;
}
