// Vela Cheats: Oberfläche des Cheat-Menüs für Ultrahand.
#define TESLA_INIT_IMPL
#include <exception_wrap.hpp>
#include <tesla.hpp>
#include "kern.hpp"

using kern::Kind;
using kern::Match;

static kern::Game game;
static kern::Search search;
static u32 epoch = 0;               // zählt hoch, sobald ein anderes Spiel läuft
static bool service = false;
static constexpr size_t PageSize = 100;

static void tell(const std::string &message) {
    if (tsl::notification) tsl::notification->showNow(ult::NOTIFY_HEADER + message, 22);
}

static std::string subtitle() {
    if (!game.running) return "Kein Spiel gestartet";
    std::string line = game.name.empty() ? kern::text("%016lX", game.title) : game.name;
    if (!game.version.empty()) line += "  " + game.version;
    return line;
}

static bool only(u64 keys, u64 key) { return (keys & key) && !(keys & ~key & ALL_KEYS_MASK); }

// Grundgerüst jeder Seite. Wechselt das Spiel, führt der Weg zurück zur ersten Seite.
class Page : public tsl::Gui {
public:
    tsl::elm::Element *createUI() override {
        auto *frame = new tsl::elm::OverlayFrame("Vela Cheats", subtitle());
        list = new tsl::elm::List();
        fill();
        frame->setContent(list);
        return frame;
    }
    // goBack löscht diese Seite, danach darf update() nichts mehr anfassen.
    bool gone() { if (born == epoch) return false; tsl::goBack(); return true; }
    void update() override { gone(); }

protected:
    tsl::elm::List *list = nullptr;
    const u32 born = epoch;

    virtual void fill() = 0;

    void header(const std::string &label) { list->addItem(new tsl::elm::CategoryHeader(label)); }

    void link(const std::string &label, const std::string &value, std::function<void()> action) {
        auto *item = new tsl::elm::ListItem(label, value);
        item->setClickListener([action = std::move(action)](u64 keys) {
            if (!only(keys, KEY_A)) return false;
            action();
            return true;
        });
        list->addItem(item);
    }

    void note(std::vector<std::string> lines) {
        const u16 height = 24 + lines.size() * 24;
        list->addItem(new tsl::elm::CustomDrawer([lines = std::move(lines)](tsl::gfx::Renderer *renderer, s32 x, s32 y, s32, s32) {
            for (size_t i = 0; i < lines.size(); i++)
                renderer->drawString(lines[i], false, x + 19, y + 26 + i * 24, 16, tsl::defaultTextColor);
        }), height);
    }
};

struct Button { u32 mask; const char *name; };
static constexpr Button Buttons[] = {
    {KEY_L, "L"}, {KEY_R, "R"}, {KEY_ZL, "ZL"}, {KEY_ZR, "ZR"}, {KEY_A, "A"}, {KEY_B, "B"}, {KEY_X, "X"}, {KEY_Y, "Y"},
    {KEY_DUP, "Hoch"}, {KEY_DDOWN, "Runter"}, {KEY_DLEFT, "Links"}, {KEY_DRIGHT, "Rechts"},
    {KEY_LSTICK, "Linker Stick"}, {KEY_RSTICK, "Rechter Stick"}, {KEY_PLUS, "Plus"}, {KEY_MINUS, "Minus"}};

static std::string keyNames(u32 keys) {
    std::string out;
    for (const auto &button : Buttons) if (keys & button.mask) out += (out.empty() ? "" : " + ") + std::string(button.name);
    return out.empty() ? "Immer an" : out;
}

// Was ein eingeschalteter Cheat gerade tut, kurz für Listen und als Satz.
static std::string effectName(size_t index, bool sentence) {
    using kern::Effect;
    const auto &cheat = game.cheats[index];
    switch (game.effect(index)) {
        case Effect::Off: return "Aus";
        case Effect::Works: return sentence ? "Wirkt" : "wirkt";
        case Effect::Partly: return sentence ? "Wirkt nur zum Teil" : "teilweise";
        case Effect::Overwritten: return sentence ? "Das Spiel überschreibt den Wert" : "überschrieben";
        case Effect::Key: { const auto names = keyNames(kern::builtInKeys(cheat.code)); return sentence ? "Wirkt, solange du drückst: " + names : names; }
        case Effect::Waiting: return sentence ? "Wartet auf den passenden Moment im Spiel" : "wartet";
        default: return sentence ? "Wirkt erst, wenn dein Spielstand läuft" : "Spielstand laden";
    }
}

// Kurz nach dem Einschalten nachsehen und melden, wenn noch etwas fehlt.
static size_t checkIndex = 0;
static u32 checkIn = 0;
static void checkSoon(size_t index) { checkIndex = index; checkIn = 40; }
static void checkNow() {
    if (!checkIn || --checkIn) return;
    if (checkIndex >= game.cheats.size() || !game.cheats[checkIndex].on) return;
    const auto effect = game.effect(checkIndex);
    if (effect != kern::Effect::Works && effect != kern::Effect::Off) tell(effectName(checkIndex, true));
}

static void switchCheat(size_t index, bool on) {
    if (auto why = game.toggle(index, on); !why.empty()) tell(why);
    else if (on) checkSoon(index);
}

static void openAdjust(size_t index);

// --- Cheats einer Gruppe ----------------------------------------------------
class CheatPage : public Page {
public:
    CheatPage(std::string label, std::vector<size_t> which) : label(std::move(label)), which(std::move(which)) {}

    void update() override {
        if (gone()) return;
        checkNow();
        // Ein Cheat kann einen anderen abschalten, deshalb alle Schalter abgleichen.
        for (auto &[index, item] : items)
            if (index < game.cheats.size() && item->getState() != game.cheats[index].on) item->setState(game.cheats[index].on);
    }

protected:
    void fill() override {
        header(label + "   \uE0E2 Anpassen");
        for (size_t index : which) {
            auto *item = new tsl::elm::ToggleListItem(game.cheats[index].name, game.cheats[index].on, "An", "Aus");
            item->setStateChangedListener([index](bool on) { switchCheat(index, on); });
            item->setClickListener([index](u64 keys) {
                if (!only(keys, KEY_X)) return false;
                openAdjust(index);
                return true;
            });
            list->addItem(item);
            items.emplace_back(index, item);
        }
    }

private:
    std::string label;
    std::vector<size_t> which;
    std::vector<std::pair<size_t, tsl::elm::ToggleListItem *>> items;
};

static void openCheats(const std::string &label, std::vector<size_t> which);

// Sehr große Gruppen (Pokémon, Animal Crossing) in Blöcken zu je 100.
class BlockPage : public Page {
public:
    BlockPage(std::string label, std::vector<size_t> which) : label(std::move(label)), which(std::move(which)) {}
protected:
    void fill() override {
        header(label);
        for (size_t from = 0; from < which.size(); from += PageSize) {
            const size_t to = std::min(from + PageSize, which.size());
            std::vector<size_t> part(which.begin() + from, which.begin() + to);
            link(game.cheats[part.front()].name, kern::text("%zu bis %zu", from + 1, to), [label = label, part] { tsl::changeTo<CheatPage>(label, part); });
        }
    }
private:
    std::string label;
    std::vector<size_t> which;
};

static void openCheats(const std::string &label, std::vector<size_t> which) {
    if (which.empty()) { tell("Keine Cheats an"); return; }
    if (which.size() > PageSize + 20) tsl::changeTo<BlockPage>(label, std::move(which));
    else tsl::changeTo<CheatPage>(label, std::move(which));
}

// --- Zahl eingeben ----------------------------------------------------------
class NumberPage : public tsl::Gui {
public:
    // decimals: Stellen hinter dem Komma
    NumberPage(std::string label, double start, int decimals, std::function<void(double)> done)
        : label(std::move(label)), done(std::move(done)), decimals(decimals), cursor(Digits - 1 - decimals) {
        u64 raw = std::clamp(start, 0.0, 9'999'999'999.0 / scale()) * scale() + 0.5;
        for (int i = Digits - 1; i >= 0; i--, raw /= 10) digits[i] = raw % 10;
    }

    tsl::elm::Element *createUI() override {
        auto *frame = new tsl::elm::OverlayFrame("Vela Cheats", subtitle(), true);
        frame->setContent(new tsl::elm::CustomDrawer([this](tsl::gfx::Renderer *renderer, s32 x, s32 y, s32 w, s32) {
            renderer->drawString(label, false, x + 19, y + 50, 20, tsl::defaultTextColor);
            const s32 step = (w - 38) / Digits;
            for (int i = 0; i < Digits; i++) {
                const s32 left = x + 19 + i * step;
                renderer->drawString(std::string(1, '0' + digits[i]), true, left + step / 2 - 9, y + 150, 32, i == cursor ? tsl::onTextColor : tsl::defaultTextColor);
                if (i == cursor) renderer->drawRect(left + 4, y + 164, step - 8, 3, tsl::onTextColor);
                if (decimals && i == Digits - decimals - 1) renderer->drawString(",", false, left + step - 5, y + 150, 32, tsl::defaultTextColor);
            }
            const char *help[] = {"Hoch, Runter   Ziffer ändern", "Links, Rechts   Stelle wechseln", "\uE0E4  halbieren     \uE0E5  verdoppeln",
                                  "\uE0E2  auf null     \uE0E3  überall 9", "\uE0E0  übernehmen     \uE0E1  zurück"};
            for (int i = 0; i < 5; i++) renderer->drawString(help[i], false, x + 19, y + 230 + i * 32, 17, tsl::defaultTextColor);
        }));
        return frame;
    }

    void update() override { if (born != epoch) tsl::goBack(); }

    bool handleInput(u64 down, u64, const HidTouchState &, HidAnalogStickState, HidAnalogStickState) override {
        if (down & KEY_LEFT) cursor = (cursor + Digits - 1) % Digits;
        else if (down & KEY_RIGHT) cursor = (cursor + 1) % Digits;
        else if (down & KEY_UP) digits[cursor] = (digits[cursor] + 1) % 10;
        else if (down & KEY_DOWN) digits[cursor] = (digits[cursor] + 9) % 10;
        else if (down & KEY_X) std::fill(std::begin(digits), std::end(digits), 0);
        else if (down & KEY_Y) { for (int i = 0; i < Digits; i++) digits[i] = i ? 9 : 0; }
        else if (down & KEY_L) set(raw() / 2);
        else if (down & KEY_R) set(raw() * 2);
        else if (down & KEY_A) {
            const double value = (double)raw() / scale();
            auto action = done;             // die Seite ist nach goBack nicht mehr da
            tsl::goBack();
            action(value);
        } else return false;
        return true;
    }

private:
    static constexpr int Digits = 10;
    std::string label;
    std::function<void(double)> done;
    int decimals, cursor, digits[Digits]{};
    const u32 born = epoch;

    double scale() const { double out = 1; for (int i = 0; i < decimals; i++) out *= 10; return out; }
    u64 raw() const { u64 out = 0; for (int digit : digits) out = out * 10 + digit; return out; }
    void set(u64 value) { value = std::min<u64>(value, 9'999'999'999); for (int i = Digits - 1; i >= 0; i--, value /= 10) digits[i] = value % 10; }
};

// --- Cheat anpassen -----------------------------------------------------------
class KeyPage : public Page {
public:
    explicit KeyPage(size_t index) : index(index) {}
protected:
    void fill() override {
        header("Nur solange gehalten");
        for (const auto &button : Buttons) {
            auto *item = new tsl::elm::ToggleListItem(button.name, game.cheats[index].keys & button.mask, "An", "Aus");
            item->setStateChangedListener([index = index, mask = button.mask, item](bool on) {
                const u32 keys = game.cheats[index].keys;
                if (auto why = game.setKeys(index, on ? keys | mask : keys & ~mask); !why.empty()) {
                    tell(why);
                    item->setState(game.cheats[index].keys & mask);
                }
            });
            list->addItem(item);
        }
        note({"Mehrere Tasten gelten zusammen.", "Ohne Taste wirkt der Cheat immer."});
    }
private:
    size_t index;
};

class CodePage : public Page {
public:
    explicit CodePage(size_t index) : index(index) {}
protected:
    void fill() override {
        header("Code");
        std::vector<std::string> lines;
        const auto &code = game.cheats[index].code;
        for (size_t i = 0; i < code.size();) {
            std::string line;
            const size_t n = std::min(kern::length(code[i]), code.size() - i);
            for (size_t k = 0; k < n; k++) line += kern::text(k ? " %08X" : "%08X", (unsigned)code[i + k]);
            lines.push_back(line);
            i += n;
        }
        // In Blöcken, damit die Liste blättern kann.
        for (size_t i = 0; i < lines.size(); i += 12) note({lines.begin() + i, lines.begin() + std::min(i + 12, lines.size())});
        link("Zurück", "", [] { tsl::goBack(); });
    }
private:
    size_t index;
};

class AdjustPage : public Page {
public:
    explicit AdjustPage(size_t index) : index(index) {}

    void update() override {
        if (gone()) return;
        auto &cheat = game.cheats[index];
        if (power && power->getState() != cheat.on) power->setState(cheat.on);
        if (keys) if (auto now = keyText(); now != shownKeys) keys->setValue(shownKeys = now);
        if (++frame % 30) return;
        if (state) state->setValue(effectName(index, false));
        for (auto &row : rows) row.item->setValue(show(row.value));
    }

protected:
    void fill() override {
        auto &cheat = game.cheats[index];
        header(cheat.name);
        power = new tsl::elm::ToggleListItem("Eingeschaltet", cheat.on, "An", "Aus");
        power->setStateChangedListener([index = index](bool on) { switchCheat(index, on); });
        list->addItem(power);
        state = new tsl::elm::ListItem("Zustand", effectName(index, false));
        state->setClickListener([index = index](u64 pressed) {
            if (!only(pressed, KEY_A)) return false;
            tell(effectName(index, true));
            return true;
        });
        list->addItem(state);
        const bool stored = cheat.stored;
        if (stored) {
            keys = new tsl::elm::ListItem("Taste", shownKeys = keyText());
            keys->setClickListener([index = index](u64 pressed) {
                if (!only(pressed, KEY_A)) return false;
                if (kern::usesKeys(kern::Game::original(game.cheats[index]))) tell("Dieser Cheat hat schon eine Taste");
                else tsl::changeTo<KeyPage>(index);
                return true;
            });
            list->addItem(keys);
            const auto values = game.adjustable(cheat);
            if (!values.empty()) header("Werte");
            for (size_t i = 0; i < values.size() && i < 40; i++) {
                const auto value = values[i];
                auto *item = new tsl::elm::ListItem(values.size() == 1 ? "Wert" : kern::text("Wert %zu", i + 1), show(value));
                item->setClickListener([index = index, value](u64 pressed) {
                    if (!only(pressed, KEY_A)) return false;
                    const bool comma = value.type == kern::Value::Float || value.type == kern::Value::FloatMove;
                    const double now = kern::decode(value.type, kern::Game::word(game.cheats[index], value));
                    const double most = kern::largest(value, kern::Game::original(game.cheats[index])[value.word]);
                    tsl::changeTo<NumberPage>("Neuer Wert, höchstens " + kern::number(most), now, comma ? 3 : 0, [index, value](double wanted) {
                        if (auto why = game.setValue(index, value, wanted); !why.empty()) tell(why);
                        else tell("Wert ist jetzt " + kern::number(kern::decode(value.type, kern::Game::word(game.cheats[index], value))));
                    });
                    return true;
                });
                list->addItem(item);
                rows.push_back({value, item});
            }
            if (values.empty()) note({"Dieser Cheat hat keine Zahl zum Ändern,", "er schaltet nur etwas um."});
            else note({"In Klammern: was gerade im Spiel steht.", "Zu hohe Werte können ein Spiel abstürzen lassen."});
        }
        header("Mehr");
        if (stored) link("Auf Original zurück", "", [index = index] { const auto why = game.resetChanges(index); tell(why.empty() ? "Zurückgesetzt" : why); });
        link("Code ansehen", "", [index = index] { tsl::changeTo<CodePage>(index); });
        if (game.isOwn(cheat)) link("Eigenen Cheat löschen", "", [index = index] { game.removeOwn(index); tell("Gelöscht"); epoch++; });
    }

private:
    struct Row { kern::Value value; tsl::elm::ListItem *item; };
    size_t index;
    tsl::elm::ToggleListItem *power = nullptr;
    tsl::elm::ListItem *keys = nullptr, *state = nullptr;
    std::string shownKeys;
    std::string keyText() const { const auto &cheat = game.cheats[index]; return keyNames(cheat.keys ? cheat.keys : kern::builtInKeys(cheat.code)); }
    std::vector<Row> rows;
    u32 frame = 0;

    std::string show(const kern::Value &value) const {
        const auto &cheat = game.cheats[index];
        std::string out = kern::number(kern::decode(value.type, kern::Game::word(cheat, value)));
        u32 now = 0;
        if (value.type <= kern::Value::Float && game.live(cheat, value, now)) out += " (" + kern::number(kern::decode(value.type, now)) + ")";
        return out;
    }
};

static void openAdjust(size_t index) { tsl::changeTo<AdjustPage>(index); }

// --- Werte-Suche --------------------------------------------------------------
static double lastNumber = 0;
static u32 ownCount = 0;
static kern::PointerSearch pointers;

static u32 encoded(double number) { return search.kind == Kind::Decimal ? kern::fromFloat(number) : (u32)std::min(number, 4294967295.0); }

static void saveOwn(std::vector<u32> code) {
    std::string label;
    do label = kern::text("Eigener Wert %u", ++ownCount);
    while (std::any_of(game.cheats.begin(), game.cheats.end(), [&](const auto &c) { return c.name == label; }));
    const auto why = game.addOwn(label, std::move(code));
    tell(why.empty() ? label + " gespeichert und an" : why);
}

// Feste Wege durch den Speicher zu einem gefundenen Wert.
class PathPage : public Page {
public:
    explicit PathPage(u64 address) : address(address) { pointers.begin(game.meta, address); }
    ~PathPage() override { pointers.stop(); }
    void update() override {
        if (gone()) return;
        if (!pointers.busy) return;
        pointers.step(12);
        state->setValue(pointers.busy ? kern::text("%d %%", pointers.percent()) : kern::text("%zu", pointers.paths.size()));
        if (pointers.busy) return;
        if (pointers.paths.empty()) { tell("Kein fester Weg gefunden"); return; }
        for (const auto &path : pointers.paths) link(kern::PointerSearch::show(path), "", [this, path] {
            u32 now = 0;
            search.read(address, now);
            saveOwn(kern::PointerSearch::cheat(path, now, search.width()));
        });
    }
    bool handleInput(u64 down, u64, const HidTouchState &, HidAnalogStickState, HidAnalogStickState) override {
        if (!pointers.busy) return false;
        if (down & KEY_B) { pointers.stop(); state->setValue("abgebrochen"); }
        return true;
    }
protected:
    void fill() override {
        header("Feste Wege");
        state = new tsl::elm::ListItem("Gefunden", "0 %");
        list->addItem(state);
        note({"A auf einem Weg speichert ihn als Cheat.", "Nicht jeder Weg übersteht einen Neustart:", "Wirkt er danach nicht, einen anderen nehmen."});
    }
private:
    u64 address;
    tsl::elm::ListItem *state = nullptr;
};

class HitPage : public Page {
public:
    explicit HitPage(kern::Hit hit) : hit(hit) {}
    void update() override {
        if (gone()) return;
        if (value && ++frame % 30 == 0) { u32 now; if (search.read(hit.address, now)) value->setValue(search.show(now)); }
    }
protected:
    void fill() override {
        u32 now = hit.value;
        search.read(hit.address, now);
        header("Fundstelle");
        value = new tsl::elm::ListItem("Wert ändern", search.show(now));
        value->setClickListener([this](u64 keys) {
            if (!only(keys, KEY_A)) return false;
            u32 now = 0;
            search.read(hit.address, now);
            const bool comma = search.kind == Kind::Decimal;
            tsl::changeTo<NumberPage>("Neuer Wert", comma ? (double)kern::asFloat(now) : (double)now, comma ? 3 : 0, [address = hit.address](double number) {
                tell(search.write(address, encoded(number)) ? "Geändert" : "Das Spiel nimmt den Wert nicht an");
            });
            return true;
        });
        list->addItem(value);
        auto *freeze = new tsl::elm::ToggleListItem("Festhalten", kern::Search::isFrozen(hit.address), "An", "Aus");
        freeze->setStateChangedListener([address = hit.address, freeze](bool on) {
            if (!search.freeze(address, on)) { freeze->setState(!on); tell("Festhalten geht hier nicht"); }
        });
        list->addItem(freeze);
        const auto &main = game.meta.main_nso_extents;
        if (hit.address >= main.base && hit.address < main.base + main.size) {
            link("Als Cheat speichern", "", [offset = hit.address - main.base, at = hit.address] {
                u32 now = 0;
                search.read(at, now);
                saveOwn(kern::Game::fixedCheat(offset, now, search.width()));
            });
            note({"Diese Stelle ist bei jedem Start gleich.", "Als Cheat bleibt der jetzige Wert dauerhaft."});
        } else {
            link("Dauerhaften Weg suchen", "", [address = hit.address] { tsl::changeTo<PathPage>(address); });
            note({"Ändern und Festhalten gelten, bis du das", "Spiel beendest. Ein dauerhafter Weg macht", "daraus einen Cheat für jeden Start."});
        }
    }
private:
    kern::Hit hit;
    tsl::elm::ListItem *value = nullptr;
    u32 frame = 0;
};

class HitListPage : public Page {
protected:
    void fill() override {
        const auto hits = search.list(PageSize);
        header(kern::text("%zu Fundstellen", hits.size()));
        for (const auto &hit : hits) {
            u32 now = hit.value;
            search.read(hit.address, now);
            link(kern::text("%lX", (unsigned long)hit.address), search.show(now), [hit] { tsl::changeTo<HitPage>(hit); });
        }
    }
};

class SearchPage : public Page {
public:
    void update() override {
        if (gone()) return;
        if (!search.busy) { if (wasBusy) { wasBusy = false; ready(); } return; }
        wasBusy = true;
        search.step(12);
        if (state) state->setValue(kern::text("%d %%", search.percent()));
    }
    // Während der Suche steht das Spiel, Eingaben würden sie nur stören.
    bool handleInput(u64 down, u64, const HidTouchState &, HidAnalogStickState, HidAnalogStickState) override {
        if (!search.busy) return false;
        if (down & KEY_B) { search.stop(); tell("Suche abgebrochen"); }
        return true;
    }
    ~SearchPage() override { search.stop(); }
protected:
    void fill() override {
        header("Werte suchen");
        state = new tsl::elm::ListItem("Fundstellen", found());
        state->setClickListener([](u64 keys) {
            if (!only(keys, KEY_A)) return false;
            if (!search.hits) tell("Noch nichts gefunden");
            else if (search.hits > PageSize) tell("Noch zu viele, bitte weiter eingrenzen");
            else tsl::changeTo<HitListPage>();
            return true;
        });
        list->addItem(state);
        link("Genauer Wert", "", [] {
            tsl::changeTo<NumberPage>("Was steht gerade im Spiel?", lastNumber, 0, [](double number) {
                lastNumber = number;
                if (search.started || search.snapshot) search.refine(Match::Equal, number); else search.begin(number);
            });
        });
        link("Unbekannter Wert", "", [] { search.reset(); search.beginUnknown(); });
        const auto narrow = [this](const char *label, Match how) {
            link(label, "", [how] {
                if (!search.started && !search.snapshot) { tell("Zuerst genau oder unbekannt suchen"); return; }
                search.refine(how, 0);
            });
        };
        narrow("Ist größer geworden", Match::Bigger);
        narrow("Ist kleiner geworden", Match::Smaller);
        narrow("Hat sich geändert", Match::Different);
        narrow("Ist gleich geblieben", Match::Same);
        header("Suche");
        kind = new tsl::elm::ListItem("Art der Zahl", names[(int)search.kind]);
        kind->setClickListener([this](u64 keys) {
            if (!only(keys, KEY_A)) return false;
            search.kind = (Kind)(((int)search.kind + 1) % 4);
            search.reset();
            kind->setValue(names[(int)search.kind]);
            ready();
            return true;
        });
        list->addItem(kind);
        link("Neu anfangen", "", [this] { search.reset(); ready(); });
        note({"1. Wert eingeben, zum Beispiel dein Geld.", "2. Im Spiel ändern, hier wieder suchen.",
              "3. Wiederholen, bis wenige übrig sind.", "Balken ohne Zahl: Kommazahl und", "Unbekannter Wert, dann größer oder kleiner.",
              "Dafür müssen 1,5 GB auf der Karte frei sein."});
    }
private:
    static constexpr const char *names[] = {"Ganze Zahl", "Kommazahl", "Kurz, bis 65535", "Klein, bis 255"};
    tsl::elm::ListItem *state = nullptr, *kind = nullptr;
    bool wasBusy = false;
    static std::string found() { return search.snapshot ? "bereit" : !search.started ? "" : kern::text(search.full ? "über %zu" : "%zu", search.hits); }
    void ready() { if (state) state->setValue(found()); }
};

// --- Prüfen: Was tun die eingeschalteten Cheats gerade? -------------------------
class CheckPage : public Page {
public:
    void update() override {
        if (gone() || ++frame % 30) return;
        for (auto &[index, item] : items) item->setValue(effectName(index, false));
    }
protected:
    void fill() override {
        header("Eingeschaltete Cheats");
        for (size_t i = 0; i < game.cheats.size(); i++) {
            if (!game.cheats[i].on || game.cheats[i].role != kern::Normal) continue;
            auto *item = new tsl::elm::ListItem(game.cheats[i].name, effectName(i, false));
            item->setClickListener([i](u64 keys) {
                if (only(keys, KEY_A)) tell(effectName(i, true));
                else if (only(keys, KEY_X)) openAdjust(i);
                else return false;
                return true;
            });
            list->addItem(item);
            items.emplace_back(i, item);
        }
        if (items.empty()) note({"Es ist noch kein Cheat eingeschaltet."});
        else note({"wirkt: steht so im Speicher des Spiels.", "überschrieben: das Spiel rechnet den Wert neu.", "Spielstand laden: im Hauptmenü noch ohne Ziel."});
    }
private:
    std::vector<std::pair<size_t, tsl::elm::ListItem *>> items;
    u32 frame = 0;
};

// --- Einstellungen ------------------------------------------------------------
class SettingsPage : public Page {
protected:
    void fill() override {
        header("Einstellungen");
        auto *keep = new tsl::elm::ToggleListItem("Cheats merken", kern::Game::remembers(), "An", "Aus");
        keep->setStateChangedListener([](bool on) { game.remember(on); });
        list->addItem(keep);
        note({"Eingeschaltete Cheats sind beim nächsten", "Start des Spiels von selbst wieder an.", "Hängt ein Spiel deshalb: L halten und starten."});
    }
};

// --- Erste Seite --------------------------------------------------------------
class MainPage : public Page {
public:
    void update() override {
        if (born != epoch) { tsl::swapTo<MainPage>(); return; }
        if (on) if (const auto now = game.active(); now != shown) { shown = now; on->setValue(kern::text("%zu", now)); }
    }
protected:
    void fill() override {
        if (!service) { header("Cheats nicht verfügbar"); note({"Atmosphère stellt die Cheats gerade nicht bereit.", "Bitte die Konsole neu starten."}); return; }
        if (!game.running) {
            header("Kein Spiel gestartet");
            link("Nochmal prüfen", "", [] { game.attach(); epoch++; });
            note({"Starte ein Spiel und öffne das Menü dann."});
            return;
        }
        header("Cheats");
        shown = game.active();
        on = new tsl::elm::ListItem("Eingeschaltet", kern::text("%zu", shown));
        on->setClickListener([](u64 keys) {
            if (!only(keys, KEY_A)) return false;
            std::vector<size_t> which;
            for (size_t i = 0; i < game.cheats.size(); i++) if (game.cheats[i].on && game.cheats[i].role == kern::Normal) which.push_back(i);
            openCheats("Eingeschaltet", std::move(which));
            return true;
        });
        list->addItem(on);
        for (size_t group = 0; group < game.groups.size(); group++) {
            const size_t count = game.count(group);
            if (!count) continue;
            link(game.groups[group], kern::text("%zu", count), [group] {
                std::vector<size_t> which;
                for (size_t i = 0; i < game.cheats.size(); i++) if (game.cheats[i].group == group && game.cheats[i].role != kern::Master) which.push_back(i);
                openCheats(game.groups[group], std::move(which));
            });
        }
        if (!game.known) {
            std::vector<std::string> lines;
            if (!game.builds) lines = {"Für dieses Spiel gibt es keine fertigen Cheats.", "Mit Werte suchen änderst du Geld, Leben", "und Ähnliches trotzdem."};
            else {
                lines = {kern::text("Es gibt Cheats für %zu andere Versionen,", game.builds), "aber nicht für deine. Cheats passen immer", "nur zu genau einer Version des Spiels."};
                std::string all;
                for (const auto &v : game.versions) if (all.size() < 34) all += (all.empty() ? "" : ", ") + v;
                if (!all.empty()) lines.push_back("Vorhanden: " + all);
            }
            note(lines);
        }
        header("Mehr");
        link("Cheats prüfen", "", [] { tsl::changeTo<CheckPage>(); });
        link("Werte suchen", "", [] { tsl::changeTo<SearchPage>(); });
        link("Alle ausschalten", "", [] { const auto why = game.allOff(); tell(why.empty() ? "Alle Cheats sind aus" : why); });
        link("Einstellungen", "", [] { tsl::changeTo<SettingsPage>(); });
    }
private:
    tsl::elm::ListItem *on = nullptr;
    size_t shown = 0;
};

class VelaCheats : public tsl::Overlay {
public:
    void initServices() override {
        // Ohne den Dienst würde das Öffnen für immer warten. Lässt er sich anmelden, gibt es ihn nicht.
        Handle handle = 0;
        const SmServiceName name = smEncodeName("dmnt:cht");
        if (R_SUCCEEDED(smRegisterService(&handle, name, false, 1))) {
            smUnregisterService(name);
            svcCloseHandle(handle);
        } else service = R_SUCCEEDED(dmntchtInitialize());
        refresh();
    }
    void exitServices() override {
        pointers.stop();
        search.stop();
        search.reset();
        if (service) dmntchtExit();
    }
    void onShow() override { refresh(); }
    void onHide() override { pointers.stop(); search.stop(); }
    std::unique_ptr<tsl::Gui> loadInitialGui() override { return initially<MainPage>(); }

private:
    static void refresh() {
        if (!service) return;
        const u64 before = game.running ? game.meta.process_id : 0;
        game.attach();
        const u64 now = game.running ? game.meta.process_id : 0;
        if (before == now) return;
        pointers.stop();
        search.stop();
        search.reset();
        epoch++;
    }
};

int main(int argc, char **argv) { return tsl::loop<VelaCheats>(argc, argv); }
