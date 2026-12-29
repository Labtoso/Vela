// Prüft kern.hpp gegen eine echte Datenbank und ein nachgebildetes Atmosphère.
#include <cassert>
#include <iostream>
#include "../source/kern.hpp"
using namespace kern;

struct Block { size_t n; u8 *p = (u8 *)calloc(n, 1); size_t size() const { return n; } u8 &operator[](size_t i) { return p[i]; } };
static Block code{256u << 20}, heap{48u << 20};
static std::map<size_t, u32> dirty;     // veränderte Stellen im Programm und ihr Ursprung
static constexpr u64 Main = 0x8000000, Heap = 0x2000000000;
static DmntCheatProcessMetadata meta;
static DmntCheatEntry slots[0x80];
static std::map<u64, DmntFrozenAddressValue> frozen;
static bool attached; static int paused;
static size_t dataStart = 48 << 20;     // ab hier beschreibbare Daten statt Programmcode

static u8 &code_at(size_t i) { return code[i]; }
static void touch(size_t offset, size_t n) { for (size_t k = offset & ~3ull; k < offset + n; k += 4) { u32 v; memcpy(&v, &code[k], 4); dirty.emplace(k, v); } }
static u8 *at(u64 a, size_t n) {
    if (a >= Main && a - Main <= code.size() - n) return &code[a - Main];
    if (a >= Heap && a - Heap <= heap.size() - n) return &heap[a - Heap];
    return nullptr;
}
extern "C" {
Result dmntchtHasCheatProcess(bool *o) { *o = attached; return 0; }
Result dmntchtForceOpenCheatProcess() { attached = true; return 0; }
Result dmntchtGetCheatProcessMetadata(DmntCheatProcessMetadata *o) { *o = meta; return 0; }
Result dmntchtReadCheatProcessMemory(u64 a, void *b, size_t n) { auto p = at(a, n); if (!p) return 1; memcpy(b, p, n); return 0; }
Result dmntchtWriteCheatProcessMemory(u64 a, const void *b, size_t n) { auto p = at(a, n); if (!p) return 1; if (a < Heap) touch(a - Main, n); memcpy(p, b, n); return 0; }
Result dmntchtQueryCheatProcessMemory(MemoryInfo *i, u64 a) {
    struct { u64 b, s; u32 t, p; } r[] = {{0, Main, 0, 0}, {Main, dataStart, 3, 5}, {Main + dataStart, code.size() - dataStart, 4, 3},
        {Main + code.size(), Heap - Main - code.size(), 0, 0}, {Heap, heap.size(), 5, 3}, {Heap + heap.size(), 0 - (Heap + heap.size()), 0, 0}};
    for (auto &x : r) if (a >= x.b && a - x.b < x.s) { *i = {x.b, x.s, x.t, 0, x.p}; return 0; }
    return 1;
}
Result dmntchtPauseCheatProcess() { paused++; return 0; }
Result dmntchtResumeCheatProcess() { paused--; return 0; }
Result dmntchtGetCheatCount(u64 *o) { *o = 0; for (auto &s : slots) *o += s.definition.num_opcodes != 0; return 0; }
Result dmntchtGetCheats(DmntCheatEntry *b, u64 m, u64 off, u64 *o) { *o = 0; u64 n = 0; for (auto &s : slots) if (s.definition.num_opcodes) { if (n++ < off) continue; if (*o < m) b[(*o)++] = s; } return 0; }
Result dmntchtToggleCheat(u32 i) { assert(i && slots[i].definition.num_opcodes); slots[i].enabled ^= 1; return 0; }
Result dmntchtAddCheat(DmntCheatDefinition *c, bool e, u32 *o) { assert(c->num_opcodes && c->num_opcodes <= 256); for (u32 i = 1; i < 128; i++) if (!slots[i].definition.num_opcodes) { slots[i] = {e, i, *c}; *o = i; return 0; } return 1; }
Result dmntchtRemoveCheat(u32 i) { slots[i] = {}; slots[i].cheat_id = i; return 0; }
Result dmntchtSetMasterCheat(DmntCheatDefinition *c) { slots[0] = {true, 0, *c}; return 0; }
Result dmntchtGetFrozenAddress(DmntFrozenAddressEntry *o, u64 a) { auto f = frozen.find(a); if (f == frozen.end()) return 1; *o = {a, f->second}; return 0; }
Result dmntchtEnableFrozenAddress(u64 a, u64 w, u64 *) { DmntFrozenAddressValue v{0, (u8)w}; memcpy(&v.value, at(a, w), w); frozen[a] = v; return 0; }
Result dmntchtDisableFrozenAddress(u64 a) { frozen.erase(a); return 0; }
}
// Ein Durchlauf der Cheats, nur feste Schreibbefehle.
static void vm() { for (auto &s : slots) if (s.enabled) { std::vector<u32> c(s.definition.opcodes, s.definition.opcodes + s.definition.num_opcodes);
    for (auto &p : patches(c)) if (p.always) if (auto q = at(Main + p.offset, p.width)) { touch(p.offset, p.width); memcpy(q, &p.value, p.width); } } }
// Spielstart: Atmosphère liest Datei und Schalter so wie in dmnt_cheat_api.cpp.
static void boot(u64 title, u64 build) {
    for (u32 i = 0; i < 128; i++) { slots[i] = {}; slots[i].cheat_id = i; }
    for (auto &[k, v] : dirty) memcpy(&code[k], &v, 4);
    dirty.clear(); frozen.clear();
    meta = {}; static u64 pid = 80; meta.process_id = ++pid; meta.title_id = title; meta.main_nso_extents = {Main, code.size()};
    u64 b = __builtin_bswap64(build); memcpy(meta.main_nso_build_id, &b, 8); attached = false;
    const std::string dir = text(SD "/atmosphere/contents/%016lX/cheats/", title), data = readFile(dir + text("%016lX.txt", build));
    assert(data.size() < 65536);
    int cur = -1;
    for (size_t i = 0; i < data.size();) {
        if (isspace(data[i])) { i++; continue; }
        if (data[i] == '[' || data[i] == '{') {
            const size_t j = data.find(data[i] == '[' ? ']' : '}', i); assert(j != std::string::npos);
            if (data[i] == '{') { cur = 0; assert(!slots[0].definition.num_opcodes); }
            else { for (cur = 1; cur < 128 && slots[cur].definition.num_opcodes; cur++); assert(cur < 128); }
            auto &d = slots[cur].definition; memset(d.readable_name, 0, 64); memcpy(d.readable_name, &data[i + 1], std::min<size_t>(j - i - 1, 63)); i = j + 1; continue;
        }
        assert(cur >= 0 && isxdigit(data[i])); auto &d = slots[cur].definition; assert(d.num_opcodes < 256);
        d.opcodes[d.num_opcodes++] = strtoul(data.substr(i, 8).c_str(), nullptr, 16); i += 8;
    }
    if (slots[0].definition.num_opcodes) slots[0].enabled = true;
    const std::string t = readFile(dir + "toggles.txt");
    for (size_t i = 0; (i = t.find('[', i)) != std::string::npos;) { const size_t j = t.find(']', i); const std::string n = t.substr(i + 1, j - i - 1).substr(0, 63); const bool on = t.compare(j + 2, 4, "true") == 0;
        for (int k = 1; k < 128; k++) if (slots[k].definition.num_opcodes && n == slots[k].definition.readable_name) { slots[k].enabled = on; break; } i = j; }
    vm();
}
static size_t words() { size_t n = 0; for (auto &s : slots) if (s.enabled) n += s.definition.num_opcodes; return n; }

int main(int argc, char **argv) {
    // 1. Jeden Stand der Datenbank öffnen
    FILE *f = fopen(Database, "rb"); assert(f); u32 h[8]; assert(fread(h, 4, 8, f) == 8); std::vector<u8> index(h[3] * 44ull);
    fseek(f, h[4], SEEK_SET); assert(fread(index.data(), 1, index.size(), f) == index.size()); fclose(f);
    size_t all = 0, fits = 0, tried = 0, odd = 0; const u32 part = argc > 1 ? atoi(argv[1]) : 0, parts = argc > 2 ? atoi(argv[2]) : 1;
    for (u32 i = part; i < h[3]; i += parts) {
        u64 title, build; memcpy(&title, &index[i * 44], 8); memcpy(&build, &index[i * 44 + 8], 8);
        boot(title, build); Game g; assert(g.attach() && g.known && !g.cheats.empty()); all += g.cheats.size();
        std::set<std::string> names;
        for (auto &c : g.cheats) { assert(!c.name.empty() && c.name.size() < 64 && c.group < g.groups.size() && c.code.size() <= 256); assert(names.insert(c.name).second || c.role == Master); }
        // 2. An, aus: das Spiel muss danach wieder im Ursprungszustand sein
        for (size_t k = 0; k < g.cheats.size(); k += 1 + g.cheats.size() / 6) {
            if (g.cheats[k].role != Normal) continue;
            tried++; auto why = g.toggle(k, true);
            if (!why.empty()) { odd++; g.allOff(); vm(); continue; }
            fits++; vm(); assert(words() <= 0x400);
        }
        // 3. Neustart: dieselben Cheats sind wieder an
        std::set<std::string> on; for (auto &c : g.cheats) if (c.on) on.insert(c.name);
        boot(title, build); Game again; assert(again.attach());
        std::set<std::string> later; for (auto &c : again.cheats) if (c.on) later.insert(c.name);
        if (on != later) { std::cout << std::hex << title << " " << build << "\n"; for (auto &n : on) if (!later.count(n)) std::cout << " fehlt " << n << "\n"; for (auto &n : later) if (!on.count(n)) std::cout << " neu " << n << "\n"; return 1; }
        again.allOff(); vm();
        for (auto &[k, v] : dirty) if (k < dataStart && memcmp(&code[k], &v, 4)) { std::cout << std::hex << title << " " << build << " Rest bei " << k << "\n"; return 1; }
        for (auto &s : slots) if (s.enabled) { std::cout << std::hex << title << ' ' << build << ' ' << s.cheat_id << ' ' << s.definition.readable_name << std::endl; return 1; }
        if (auto left = readFile(again.cheatFile()); !left.empty()) { std::cout << std::hex << title << ' ' << build << " Datei nicht leer: " << left.substr(0, 200) << std::endl; return 1; }
    }
    std::cout << "Stände " << h[3] << ", Cheats " << all << ", geschaltet " << fits << "/" << tried << ", abgelehnt " << odd << "\n";

    // 4. Fremde Datei bleibt erhalten
    u64 title, build; memcpy(&title, &index[0], 8); memcpy(&build, &index[8], 8);
    const std::string foreign = "[Fremd]\n04000000 00000100 AABBCCDD\n\n[Fremd 2]\n04000000 00000200 AABBCCDD\n";
    Game g; g.title = title; g.build = build; writeFile(g.cheatFile(), foreign); boot(title, build); Game a; assert(a.attach());
    size_t fr = 0; for (; a.cheats[fr].name != "Fremd"; fr++); assert(a.toggle(fr, true).empty()); size_t k = 0; while (a.cheats[k].role != Normal) k++; assert(a.toggle(k, true).empty());
    boot(title, build); Game b; b.attach(); assert(b.active() == 2); b.remember(false); assert(readFile(b.cheatFile()).find("Fremd 2") != std::string::npos);
    boot(title, build); Game c; c.attach(); assert(c.active() == 1); c.remember(true); c.allOff(); auto left = readFile(c.cheatFile()); assert(left.find("[Fremd]") != std::string::npos && left.find("[Fremd 2]") != std::string::npos);

    // 5. Werte-Suche mit wechselndem Wert
    srand(1); for (size_t i = 0; i + 4 <= heap.size(); i += 4) { u32 v = rand() % 200000; memcpy(&heap[i], &v, 4); }
    const u64 gold = 0x1234560; auto set = [&](u32 v) { memcpy(&heap[gold], &v, 4); };
    Search s; set(1500); s.begin(1500); while (s.busy) { assert(paused == 1); s.step(5); } assert(paused == 0 && s.hits > 1);
    const size_t firstHits = s.hits; set(1425); s.refine(Match::Equal, 1425); while (s.busy) s.step(5); auto l = s.list(100); assert(l.size() == 1 && l[0].address == Heap + gold && l[0].value == 1425);
    assert(s.write(l[0].address, 99999)); u32 v; memcpy(&v, &heap[gold], 4); assert(v == 99999); assert(s.freeze(l[0].address, true) && Search::isFrozen(l[0].address)); assert(s.write(l[0].address, 5) && frozen[l[0].address].value == 5);
    s.reset(); s.kind = Kind::Decimal; float hp = 57.3f; memcpy(&heap[gold], &hp, 4); s.begin(57); while (s.busy) s.step(5); hp = 41.8f; memcpy(&heap[gold], &hp, 4); s.refine(Match::Smaller, 0); while (s.busy) s.step(5); l = s.list(9); assert(l.size() == 1 && l[0].address == Heap + gold); assert(s.show(l[0].value) == "41.80");
    s.begin(41); s.stop(); assert(paused == 0 && !s.busy);
    // 6. Fester Wert im Programm wird zum eigenen Cheat und überlebt den Neustart
    assert(c.addOwn("Eigener Wert 1", Game::fixedCheat(dataStart + 64, 777, 4)).empty()); vm(); memcpy(&v, &code[dataStart + 64], 4); assert(v == 777);
    boot(title, build); Game d; d.attach(); size_t o = 0; for (; d.cheats[o].name != "Eigener Wert 1"; o++); assert(d.cheats[o].on && d.isOwn(d.cheats[o])); d.allOff(); boot(title, build); Game e; e.attach(); for (o = 0; e.cheats[o].name != "Eigener Wert 1"; o++); assert(!e.cheats[o].on); e.removeOwn(o); boot(title, build); Game x; x.attach(); for (auto &q : x.cheats) assert(q.name != "Eigener Wert 1");
    // 7. Werte und Tasten ändern, Neustart, zurücksetzen
    size_t changed = 0, keyed = 0, liveSeen = 0;
    for (u32 i = 1 + part * 7; i < h[3]; i += parts * 11) {
        memcpy(&title, &index[i * 44], 8); memcpy(&build, &index[i * 44 + 8], 8);
        boot(title, build); Game p; p.attach(); p.allOff();
        for (size_t k = 0; k < p.cheats.size(); k += 1 + p.cheats.size() / 5) {
            if (p.cheats[k].role != Normal) continue;
            const auto before = p.cheats[k].code; const auto vals = p.adjustable(p.cheats[k]);
            for (auto &val : vals) { assert(val.word < before.size()); u32 now; liveSeen += p.live(p.cheats[k], val, now); const double was = decode(val.type, Game::word(p.cheats[k], val)); (void)was; }
            if (!p.toggle(k, true).empty()) { p.allOff(); continue; }
            if (!vals.empty()) {
                const auto val = vals.back(); const double aim = decode(val.type, before[val.word]) == 3 ? 2 : 3;
                if (!p.setValue(k, val, aim).empty()) continue;
                assert(decode(val.type, Game::word(p.cheats[k], val)) == aim || largest(val, before[val.word]) < aim || val.type == Value::Move || val.type == Value::Add);
                changed++;
            }
            const bool key = p.setKeys(k, 0x40).empty(); keyed += key;
            const std::string name = p.cheats[k].name; const auto code = p.cheats[k].code; const bool on = p.cheats[k].on;
            boot(title, build); Game q; q.attach(); size_t z = 0; for (; z < q.cheats.size() && q.cheats[z].name != name; z++);
            if (z == q.cheats.size() || q.cheats[z].code != code || q.cheats[z].on != on) { std::cout << std::hex << title << ' ' << build << ' ' << name << " geändert, aber nicht gemerkt" << std::endl; return 1; }
            { auto why = q.resetChanges(z); if (q.cheats[z].code != before || !q.cheats[z].base.empty()) { std::cout << std::hex << title << ' ' << build << ' ' << name << " nicht zurückgesetzt: " << why << " " << q.cheats[z].name << " " << q.cheats[z].base.size() << " " << before.size() << " " << q.cheats[z].code.size() << " " << vals.size() << std::endl; for (auto x : before) std::cout << x << " "; std::cout << std::endl; for (auto x : q.cheats[z].code) std::cout << x << " "; std::cout << std::endl; return 1; } } q.allOff(); vm();
            for (auto &[a, v] : dirty) if (a < dataStart && memcmp(&code_at(a), &v, 4)) { std::cout << std::hex << title << ' ' << build << ' ' << name << " Rest" << std::endl; return 1; }
            if (auto left = readFile(q.cheatFile()); !left.empty()) { std::cout << std::hex << title << ' ' << build << ' ' << name << " Datei: " << left.substr(0, 300) << std::endl; return 1; } boot(title, build); p = Game(); p.attach();
        }
    }
    // 8. FMOV-Zahlen stimmen mit bekannten Befehlen überein
    assert(fmovValue(0x1E2E1000) == 1 && fmovValue(0x1E201000) == 2 && fmovValue(0x1E249000) == 10 && fmovNearest(0x1E2E1000, 2) == 0x1E201000);
    // 9. Unbekannter Wert über ein Abbild, dann der Zeigerweg über einen Neustart
    s.reset(); s.kind = Kind::Decimal; auto bar = [&](float x) { memcpy(&heap[gold], &x, 4); };
    bar(80); s.beginUnknown(); while (s.busy) s.step(5); assert(s.snapshot && paused == 0); bar(61); s.refine(Match::Smaller, 0); while (s.busy) s.step(5); assert(s.hits == 1 && s.list(1)[0].address == Heap + gold && !s.snapshot);
    auto chain = [&](u64 inner, u64 outer) { u64 p1 = Heap + inner, p2 = Heap + outer; memcpy(&heap[outer + 0x18], &p1, 8); memcpy(&code[dataStart + 0x100], &p2, 8); };
    chain(gold - 0x40, 0x800000); PointerSearch ps; ps.begin(meta, Heap + gold); while (ps.busy) ps.step(5); assert(paused == 0 && !ps.paths.empty());
    const auto &way = ps.paths[0]; assert(way.main == dataStart + 0x100 && way.offsets == std::vector<u32>({0x18, 0x40})); assert(PointerSearch::show(way) == text("main+%lX +18 +40", dataStart + 0x100));
    const auto made = PointerSearch::cheat(way, fromFloat(100), 4); assert(kern::patches(made).empty()); size_t walk = 0; while (walk < made.size()) walk += length(made[walk]); assert(walk == made.size());
    chain(0x20000, 0x900000); float five = 5; memcpy(&heap[0x20040], &five, 4); Cheat probe; probe.code = made; u32 seen = 0; Game m; m.meta = meta; const auto pv = m.adjustable(probe); assert(pv.size() == 1 && pv[0].type == Value::Float && m.live(probe, pv[0], seen) && asFloat(seen) == 5);
    std::cout << "Werte geändert " << changed << ", Tasten " << keyed << ", im Spiel gelesen " << liveSeen << ", Zeigerweg gefunden\n";
    std::cout << "Fremde Datei, Suche (" << firstHits << " -> 1), Eigener Wert: in Ordnung\n";
}
