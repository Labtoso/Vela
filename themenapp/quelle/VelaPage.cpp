#include "VelaPage.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <filesystem>
#include <format>
#include <sstream>
#include <utility>

#include "../ViewFunctions.hpp"
#include "../UI/UIManagement.hpp"
#include "../fs.hpp"
#include "../SwitchThemesCommon/Common.hpp"
#include "../SwitchTools/PatchMng.hpp"
#include "Bereit.hpp"
#include "Laden.hpp"

namespace
{
	const std::string Root = SD_PREFIX "/config/vela/";
	const std::string Choice = Root + "einstellungen.ini";
	const std::string UltrahandConfig = SD_PREFIX "/config/ultrahand/config.ini";
	const std::string StandFile = "config/vela/theme_stand"; // Which version of a theme a folder holds.
	const std::string Original = "original"; // Nintendo's home menu and the look hekate comes with.
	const std::vector<std::string> Titles = { "0100000000001000", "0100000000001007", "0100000000001013", "0100000000001003" };

	std::string Firmware()
	{
		return std::format("{}.{}.{}", hos::Version.major, hos::Version.minor, hos::Version.micro);
	}

	std::string ReadText(const std::string& path)
	{
		if (!fs::Exists(path))
			return "";
		auto data = fs::OpenFile(path);
		return std::string(data.begin(), data.end());
	}

	// Changes one value and leaves the rest of the file as it is.
	void SetIni(const std::string& path, const std::string& section, const std::string& key, const std::string& value)
	{
		std::istringstream in(ReadText(path));
		std::string line, out;
		bool inside = false, written = false;

		while (std::getline(in, line))
		{
			if (!line.empty() && line.back() == '\r')
				line.pop_back();

			if (line.starts_with("["))
			{
				if (inside && !written)
				{
					out += key + "=" + value + "\n";
					written = true;
				}
				inside = line == "[" + section + "]";
			}
			else if (inside)
			{
				auto name = line.substr(0, line.find('='));
				name.erase(name.find_last_not_of(' ') + 1);
				if (name == key)
				{
					if (!written)
						out += key + "=" + value + "\n";
					written = true;
					continue;
				}
			}
			out += line + "\n";
		}

		if (!written)
			out += (inside ? "" : "[" + section + "]\n") + key + "=" + value + "\n";

		fs::CreateDirectory(fs::GetParentDir(path));
		fs::WriteFile(path, { reinterpret_cast<const u8*>(out.data()), out.size() });
	}

	std::string GetIni(const std::string& path, const std::string& key)
	{
		std::istringstream in(ReadText(path));
		std::string line;
		while (std::getline(in, line))
			if (line.starts_with(key + "="))
				return line.substr(key.size() + 1, line.find_last_not_of("\r ") - key.size());
		return "";
	}

	// What matters in the newest crash report of the home menu, once for every report. It fits on one photo.
	// The first ones hold what the function was called with, the later ones what it was working on.
	bool Register(const std::string& key)
	{
		constexpr std::array shown = { "X[00]", "X[01]", "X[02]", "X[03]", "X[08]", "X[19]", "X[20]", "X[21]", "X[22]" };
		return std::ranges::find(shown, key) != shown.end();
	}

	std::string CrashReport()
	{
		const std::string seen = Root + "home/bericht", folder = SD_PREFIX "/atmosphere/crash_reports";
		std::string newest;
		std::error_code error;
		for (auto& entry : std::filesystem::directory_iterator(folder, error))
		{
			const auto name = fs::GetFileName(entry.path().string());
			if (name.ends_with("_0100000000001000.log") && name > newest)
				newest = name;
		}
		if (newest.empty() || ReadText(seen) == newest)
			return "";
		fs::CreateDirectory(Root + "home");
		fs::WriteFile(seen, { reinterpret_cast<const u8*>(newest.data()), newest.size() });

		std::istringstream in(ReadText(folder + "/" + newest));
		std::string out = "Das HOME-Menü ist abgestürzt. Ein Foto von dieser Seite hilft, die Ursache zu finden.\n\n";
		size_t calls = 0;
		for (std::string line; std::getline(in, line) && !line.starts_with("Module Info");)
		{
			std::istringstream words(line);
			std::string key, rest;
			std::getline(words >> std::ws, key, ':');
			std::getline(words >> std::ws, rest);
			const bool call = key.starts_with("ReturnAddress");
			if (call && ++calls > 16)
				continue;
			// Inside of a module only the distance to its start says something.
			const auto from = rest.find('('), to = rest.find(')');
			if (from != std::string::npos && to != std::string::npos && to > from)
				rest = rest.substr(from + 1, to - from - 1);
			if (call)
				out += (calls == 1 ? "Aufrufe: " : ", ") + rest;
			else if (key == "Result" || key == "Type" || key == "Fault Address" || key == "PC" || key == "LR" || Register(key))
				out += key + ": " + rest + (key.starts_with("X[") && key != "X[03]" && key != "X[22]" ? "  " : "\n");
		}
		return out + "\n\n" + newest + ", " + Firmware() + ", " + ReadText(Root + "home/versuch");
	}

	void CopyFolder(const std::string& from, const std::string& to)
	{
		fs::CreateDirectory(to);
		for (auto& entry : std::filesystem::directory_iterator(from))
		{
			auto name = fs::GetFileName(entry.path().string());
			if (entry.is_directory())
				CopyFolder(from + name + "/", to + name + "/");
			else
				fs::WriteFile(to + name, fs::OpenFile(from + name));
		}
	}

	ImU32 Color(const std::string& text)
	{
		auto v = std::stoul(text, nullptr, 16);
		return IM_COL32(v >> 16 & 255, v >> 8 & 255, v & 255, 255);
	}

	ImageRef Picture(const std::string& name)
	{
		return std::make_shared<RenderImage>(fs::OpenFile(ASSET("vela/") + name));
	}

	std::string FolderOf(const std::string& name, bool whole)
	{
		return Root + (whole ? "themes/" : "hekate/") + name + "/";
	}
}

VelaPage::VelaPage() : IPage("Vela Themes")
{
	Active = GetIni(Choice, "theme");
	ActiveHekate = GetIni(Choice, "hekate");
	Sounds = GetIni(Choice, "toene") == "1";
	Stand = ReadText(ASSET("vela/stand"));

	std::istringstream list(ReadText(ASSET("vela/themes.txt")));
	std::string line;
	size_t start = 0;
	while (std::getline(list, line))
	{
		std::istringstream row(line);
		std::string kind, back, text, soft, accent, onAccent;
		Look look;
		if (!(row >> look.Name >> look.Title >> kind >> back >> text >> soft >> accent >> onAccent))
			continue;
		// Words are joined there, because a blank separates the values.
		std::ranges::replace(look.Title, '_', ' ');
		for (auto& value : look.Drift)
			row >> value;
		look.Whole = kind == "komplett";
		look.Back = Color(back);
		look.Text = Color(text);
		look.Soft = Color(soft);
		look.Accent = Color(accent);
		look.OnAccent = Color(onAccent);
		if (look.Name == Active)
			start = Looks.size();
		Looks.push_back(std::move(look));
	}

	if (Looks.empty())
		throw std::runtime_error("themes.txt");
	Select(start);
}

bool VelaPage::Fits(size_t tab) const
{
	const auto& look = Looks[Selected];
	return tab == Info || (tab == Home ? look.Whole : look.Name != Original);
}

void VelaPage::Select(size_t index)
{
	if (index != Selected || !Moving)
	{
		Moving.reset();
		MoveAt = ImGui::GetTime() + 0.25;
	}
	Selected = index;
	Done = false;
	Message.clear();

	auto& look = Looks[index];
	const bool original = look.Name == Original;
	// Every theme keeps its own kind. Older versions had one for all.
	auto kind = GetIni(Choice, "fassung_" + look.Name);
	if (kind.empty() && look.Name == Active)
		kind = GetIni(Choice, "fassung");
	Animated = kind.starts_with("hekate");
	Offline = kind.ends_with("schlank");
	if (!look.Ready)
	{
		if (look.Whole)
		{
			look.Wall = Picture(look.Name + ".jpg");
			look.Front = Picture(look.Name + ".png");
		}
		if (look.Whole && !original)
		{
			look.Slim = Picture(look.Name + "_schlank.png");
			look.Sheet = Picture(look.Name + "_bogen.png");
			look.Scene = std::make_shared<Leben>(ReadText(ASSET("vela/") + look.Name + ".json"));
		}
		if (!original)
			look.Boot = Picture(look.Name + "_hekate.jpg");
		std::istringstream about(ReadText(ASSET("vela/") + look.Name + ".txt"));
		for (std::string line; std::getline(about, line);)
			look.About.push_back(line);
		look.Ready = true;
	}
	Loaded = original || ReadText(FolderOf(look.Name, look.Whole) + StandFile) == Stand;
	if (!Fits(Shown))
		Shown = look.Whole ? Home : original ? Info : Hekate;
}

// The names are those of the files, see LOOKS in themen.py.
std::string VelaPage::Kind() const
{
	return Animated ? Offline ? "hekate_schlank" : "hekate" : Offline ? "schlank" : "treibend";
}

void VelaPage::Choose(bool animated, bool offline)
{
	const auto& name = Looks[Selected].Name;
	Animated = animated;
	Offline = offline;
	SetIni(Choice, "vela", "fassung_" + name, Kind());
	Shown = Home;
	Done = false;
	Message = name == Active ? "A übernimmt die Änderung" : "";
}

void VelaPage::Change(int step)
{
	do
		Shown = (Shown + Tabs + step) % Tabs;
	while (!Fits(Shown));
}

// The same movement as in the home menu, see leben.py and DRIFT in themen.py.
void VelaPage::DrawHome(const Look& look, ImVec2 from, ImVec2 to) const
{
	auto draw = ImGui::GetWindowDrawList();
	const bool moving = look.Scene && Animated;
	if (moving)
		look.Scene->Zeichnen(draw, look.Sheet->TextureId, from, to, ImGui::GetTime());
	else
	{
		const auto [period, dx, dy, turn, size, wide, high] = look.Drift;
		const float unit = (to.x - from.x) / 1280;
		const float a = std::fmod(ImGui::GetTime(), (double)period) * 2 * IM_PI / period;
		const float angle = turn * std::sin(a) * IM_PI / 180, cos = std::cos(angle), sin = std::sin(angle);
		const float x = 640 * (size + wide * std::sin(2 * a)), y = 360 * (size + high * std::sin(2 * a));
		const ImVec2 middle{ from.x + (640 + dx * std::sin(a)) * unit, from.y + (360 - dy * std::sin(2 * a)) * unit };

		auto corner = [&](float cx, float cy) {
			return ImVec2(middle.x + (cx * cos + cy * sin) * unit, middle.y + (cy * cos - cx * sin) * unit);
		};
		draw->PushClipRect(from, to, true);
		draw->AddImageQuad(look.Wall->TextureId, corner(-x, -y), corner(x, -y), corner(x, y), corner(-x, y));
		draw->PopClipRect();
	}
	draw->AddImage((look.Slim && Offline ? look.Slim : look.Front)->TextureId, from, to);
}

void VelaPage::Render(int X, int Y)
{
	const Look look = Looks[Selected];
	const bool original = look.Name == Original;

	ImGui::PushStyleColor(ImGuiCol_WindowBg, look.Back);
	Utils::ImGuiNextFullScreen();
	ImGui::Begin("Vela Themes", nullptr, DefaultWinFlags | ImGuiWindowFlags_NoNav);
	auto draw = ImGui::GetWindowDrawList();

	// Everything that can be touched, whether it is drawn as a button or not.
	auto touch = [&](const std::string& name, ImVec2 from, ImVec2 to) {
		ImGui::SetCursorPos(from);
		return ImGui::InvisibleButton(name.c_str(), { to.x - from.x, to.y - from.y });
	};
	size_t touched = Selected;

	// Names on the left. A dot marks what is switched on.
	const float top = 28, bottom = 632, line = 44;
	const auto starts = [&](size_t i) { return !i || Looks[i].Whole != Looks[i - 1].Whole; };
	float place = 0, tall = 0;
	for (size_t i = 0; i < Looks.size(); i++)
	{
		tall += starts(i) ? (i ? 54 : 40) : 0;
		if (i == Selected)
			place = tall;
		tall += line;
	}
	// The list is longer than the screen. The selected row stays near the middle.
	const float aim = std::clamp(place + line / 2 - (bottom - top) / 2, 0.0f, std::max(0.0f, tall - (bottom - top)));
	Rolled = Rolled < 0 ? aim : Rolled + (aim - Rolled) * std::min(1.0f, ImGui::GetIO().DeltaTime * 14);
	if (std::abs(aim - Rolled) < 0.5f)
		Rolled = aim;
	float y = top - Rolled;
	ImGui::PushClipRect({ 0, top }, { 360, bottom }, true);
	for (size_t i = 0; i < Looks.size(); i++)
	{
		const auto& row = Looks[i];
		if (starts(i))
		{
			y += i ? 14 : 0;
			draw->AddText(font25, 23, { 56, y + 8 }, look.Soft, row.Whole ? "Komplett" : "Nur hekate");
			y += 40;
		}
		const bool on = i == Selected, active = row.Name == (row.Whole ? Active : ActiveHekate);
		if (on)
			draw->AddRectFilled({ 40, y }, { 340, y + 43 }, look.Accent);
		draw->AddText(font30, 31, { 56, y + 6 }, on ? look.OnAccent : look.Text, row.Title.c_str());
		if (active)
			draw->AddCircleFilled({ 318, y + 22 }, 6, on ? look.OnAccent : look.Accent, 24);
		if (y > top - line && y < bottom && touch(row.Name, { 40, y }, { 340, y + 43 }))
			touched = i;
		y += line;
	}
	ImGui::PopClipRect();
	// More above or below.
	if (Rolled > 1)
		draw->AddTriangleFilled({ 182, 20 }, { 198, 20 }, { 190, 11 }, look.Soft);
	if (tall - Rolled > bottom - top + 1)
		draw->AddTriangleFilled({ 182, 638 }, { 190, 647 }, { 198, 638 }, look.Soft);

	// Pages of the selected theme.
	const ImVec2 from{ 380, 88 }, to{ 1240, 571.75f };
	float x = from.x;
	draw->AddText(font25, 23, { x, 40 }, look.Soft, "L");
	x += 30;
	const char* names[] = { "HOME-Menü", "hekate", "Inhalt" };
	for (size_t i = 0; i < Tabs; i++)
	{
		if (!Fits(i))
			continue;
		const float width = font30->CalcTextSizeA(30, FLT_MAX, 0, names[i]).x;
		draw->AddText(font30, 30, { x, 34 }, i == Shown ? look.Text : look.Soft, names[i]);
		if (i == Shown)
			draw->AddRectFilled({ x, 72 }, { x + width, 75 }, look.Accent);
		if (touch(names[i], { x - 14, 24 }, { x + width + 14, 80 }))
			Shown = i;
		x += width + 36;
	}
	draw->AddText(font25, 23, { x - 6, 40 }, look.Soft, "R");

	if (Shown == Info)
	{
		float line = from.y + 16;
		for (size_t i = 0; i + 1 < look.About.size(); i += 2)
		{
			draw->AddText(font25, 25, { from.x, line }, look.Accent, look.About[i].c_str());
			const auto& text = look.About[i + 1];
			draw->AddText(font25, 25, { from.x + 190, line }, look.Text, text.c_str(), nullptr, to.x - from.x - 190);
			line += font25->CalcTextSizeA(25, FLT_MAX, to.x - from.x - 190, text.c_str()).y + 18;
		}
	}
	else
	{
		if (Shown == Home)
			DrawHome(look, from, to);
		else
			draw->AddImage(Moving ? Moving->Bild(ImGui::GetTime()) : look.Boot->TextureId, from, to);
		draw->AddRect(from, to, look.Soft);
	}

	int tapped = -1;
	auto action = [&](int id, const char* key, const std::string& text, float left, float top, bool filled) {
		const std::string whole = std::string(key) + "   " + text;
		const float width = font30->CalcTextSizeA(27, FLT_MAX, 0, whole.c_str()).x + 40;
		const ImVec2 a{ left, top }, b{ left + width, top + 48 };
		if (filled)
			draw->AddRectFilled(a, b, look.Accent);
		else
			draw->AddRect(a, b, look.Soft, 0, 0, 1.5f);
		draw->AddText(font30, 27, { left + 20, top + 10 }, filled ? look.OnAccent : look.Text, whole.c_str());
		if (touch(key, a, b))
			tapped = id;
		return b.x + 14;
	};

	int chosen = -1;
	if (look.Whole && !original)
	{
		// Two switches, both sides are always visible and the selected one is filled.
		auto either = [&](int id, const char* key, float left, bool second, const char* one, const char* two) {
			draw->AddText(font25, 25, { left, 600 }, look.Soft, key);
			left += 26;
			const float first = left;
			for (int side = 0; side < 2; side++)
			{
				const bool on = second == (side == 1);
				const char* text = side ? two : one;
				const float width = font30->CalcTextSizeA(27, FLT_MAX, 0, text).x + 36;
				if (on)
					draw->AddRectFilled({ left, 588 }, { left + width, 636 }, look.Accent);
				draw->AddText(font30, 27, { left + 18, 598 }, on ? look.OnAccent : look.Text, text);
				if (touch(text, { left, 588 }, { left + width, 636 }) && !on)
					chosen = id;
				left += width;
			}
			draw->AddRect({ first, 588 }, { left, 636 }, look.Soft, 0, 0, 1.5f);
			return left + 22;
		};
		float left = either(0, "Y", from.x, Animated, "Statisch", "Animiert (experimentell)");
		left = either(1, "+", left, Offline, "Alle Symbole", "Ohne Online");
		action(4, "-", Sounds ? "Klänge an" : "Klänge aus", left, 588, false);
	}
	float next = action(0, "A", "Einschalten", 40, 656, !Done);
	next = action(1, "X", "Neu starten", next, 656, Done);
	next = action(2, "B", "Beenden", next, 656, false);

	const std::string note = !Message.empty() ? Message : Loaded ? "" : "Wird beim Einschalten geladen";
	const auto size = font25->CalcTextSizeA(25, FLT_MAX, 0, note.c_str());
	draw->AddText(font25, 25, { to.x - size.x, 668 }, look.Soft, note.c_str());

	ImGui::End();
	ImGui::PopStyleColor();

	if (chosen >= 0)
		Choose(Animated != (chosen == 0), Offline != (chosen == 1));
	if (tapped >= 0)
		Tapped = tapped;
	if (touched != Selected)
		Select(touched);
}

void VelaPage::Update()
{
	const int tapped = std::exchange(Tapped, -1);
	const auto& look = Looks[Selected];

	if (!std::exchange(Asked, true))
	{
		if (const auto report = CrashReport(); !report.empty())
			return Dialog(report);
	}

	if (Shown == Hekate && !Moving && MoveAt && ImGui::GetTime() >= MoveAt)
	{
		MoveAt = 0;
		// Without it the page simply shows the still picture.
		try
		{
			Moving = std::make_unique<Bewegung>(fs::OpenFile(ASSET("vela/") + look.Name + "_hekate.zip"));
		}
		catch (const std::exception& error)
		{
			LOGf("Preview: %s\n", error.what());
		}
	}

	if (NAV_DOWN)
		Select((Selected + 1) % Looks.size());
	else if (NAV_UP)
		Select((Selected + Looks.size() - 1) % Looks.size());
	else if (KeyPressed(GLFW_GAMEPAD_BUTTON_LEFT_BUMPER) || NAV_LEFT)
		Change(-1);
	else if (KeyPressed(GLFW_GAMEPAD_BUTTON_RIGHT_BUMPER) || NAV_RIGHT)
		Change(1);
	else if (KeyPressed(GLFW_GAMEPAD_BUTTON_A) || tapped == 0)
		Apply();
	else if (KeyPressed(GLFW_GAMEPAD_BUTTON_X) || tapped == 1)
		PlatformReboot();
	else if (KeyPressed(GLFW_GAMEPAD_BUTTON_B) || (KeyPressed(GLFW_GAMEPAD_BUTTON_START) && (!look.Whole || look.Name == Original)) || tapped == 2)
		App::Quit();
	else if (look.Whole && look.Name != Original && KeyPressed(GLFW_GAMEPAD_BUTTON_Y))
		Choose(!Animated, Offline);
	else if (look.Whole && look.Name != Original && KeyPressed(GLFW_GAMEPAD_BUTTON_START))
		Choose(Animated, !Offline);
	else if (look.Whole && look.Name != Original && (KeyPressed(GLFW_GAMEPAD_BUTTON_BACK) || tapped == 4))
	{
		Sounds = !Sounds;
		Done = false;
		Message.clear();
	}
}

// Makes the files for the home menu. They stay on the card, the next time it only takes a moment.
void VelaPage::Prepare(const Look& look, const std::string& folder, bool lock)
{
	HomeBereiten({ look.Name, look.Title, Kind(), Stand, lock, Sounds }, ASSET("vela/"), folder);

	// The service vela-home makes them again from here after a firmware update.
	const std::string source = Root + "home/quelle/" + look.Name + "/", stand = source + "stand";
	if (ReadText(stand) == Stand)
		return;
	fs::DeleteDirectory(source);
	fs::CreateDirectory(source + "klang/" + look.Name);
	for (auto& entry : std::filesystem::directory_iterator(ASSET("vela")))
	{
		const auto name = fs::GetFileName(entry.path().string());
		if (name.starts_with(look.Name + "_") && name.ends_with(".nxtheme"))
			fs::WriteFile(source + name, fs::OpenFile(ASSET("vela/") + name));
	}
	for (auto& entry : std::filesystem::directory_iterator(ASSET("vela/klang/") + look.Name))
	{
		const auto name = "klang/" + look.Name + "/" + fs::GetFileName(entry.path().string());
		fs::WriteFile(source + name, fs::OpenFile(ASSET("vela/") + name));
	}
	fs::WriteFile(source + "stand", { reinterpret_cast<const u8*>(Stand.data()), Stand.size() });
}

void VelaPage::Apply()
{
	const Look look = Looks[Selected];
	const bool original = look.Name == Original;
	const std::string cfw = fs::path::CfwFolder(), files = FolderOf(look.Name, look.Whole);

	try
	{
		if (!original && ReadText(files + StandFile) != Stand)
		{
			try
			{
				ThemeLaden(look.Name, look.Title);
			}
			catch (const std::exception&)
			{
				// An older copy on the card is better than nothing.
				if (!fs::Exists(files + "bootloader/res/theme.ini"))
					throw;
			}
		}

		bool lock = true;
		if (look.Whole)
		{
			const auto folder = Root + "home/" + Firmware() + "/" + look.Name + "/";
			if (!original)
			{
				// Since 9.0 the lock screen needs a patch that fits the home menu exactly.
				lock = PatchMng::EnsureInstalled() == PatchMng::InstallResult::Ok;
				Prepare(look, folder, lock);
				fs::cfw::SetFolder(cfw);
			}

			DisplayLoading(look.Title + " wird eingeschaltet");
			for (const auto& id : Titles)
				fs::DeleteDirectory(cfw + "contents/" + id + "/romfs");
			if (!original)
				CopyFolder(folder + "contents/", cfw + "contents/");
		}

		// hekate, boot logo and installer.
		if (fs::DirectoryExists(files))
			CopyFolder(files, SD_PREFIX "/");
		// Without a theme hekate takes its colors from here.
		const std::string nyx = SD_PREFIX "/bootloader/nyx.ini";
		SetIni(nyx, "config", "themebg", original ? "2d2d2d" : "000000");
		SetIni(nyx, "config", "themecolor", original ? "167" : "22");
		SetIni(Choice, "vela", "hekate", ActiveHekate = look.Whole ? "komplett" : look.Name);

		if (look.Whole)
		{
			SetIni(Choice, "vela", "theme", Active = look.Name);
			SetIni(Choice, "vela", "home", look.Name);
			SetIni(Choice, "vela", "fassung", Kind());
			SetIni(Choice, "vela", "toene", Sounds ? "1" : "0");
			// The service vela-home must not bring this back after hekate switched it off because of a crash.
			const auto tried = std::format("{} {} {} {} fertig", Firmware(), look.Name, Kind(), Stand);
			fs::CreateDirectory(Root + "home");
			fs::WriteFile(Root + "home/versuch", { reinterpret_cast<const u8*>(tried.data()), tried.size() });
			const std::string state = original ? "fremd" : "eigen " + Firmware();
			fs::WriteFile(Root + "home/zustand", { reinterpret_cast<const u8*>(state.data()), state.size() });

			// Ultrahand and Sphaira.
			const std::string own = SD_PREFIX "/config/ultrahand/";
			if (original)
			{
				// Without this file Ultrahand has its own colors.
				if (fs::Exists(own + "theme.ini"))
					fs::Delete(own + "theme.ini");
				SetIni(UltrahandConfig, "ultrahand", "current_theme", "default");
			}
			else if (fs::Exists(own + "themes/" + look.Name + ".ini"))
			{
				fs::WriteFile(own + "theme.ini", fs::OpenFile(own + "themes/" + look.Name + ".ini"));
				SetIni(UltrahandConfig, "ultrahand", "current_theme", look.Name);
			}
			const std::string wallpaper = look.Name + ".uaw";
			const bool moving = fs::Exists(own + "wallpapers/" + wallpaper);
			if (moving || original)
			{
				if (fs::Exists(own + "wallpaper.rgba"))
					fs::Delete(own + "wallpaper.rgba");
				SetIni(own + "wallpaper.ini", "wallpaper", "animated", moving ? "/config/ultrahand/wallpapers/" + wallpaper : "");
				SetIni(UltrahandConfig, "ultrahand", "current_wallpaper", moving ? wallpaper : "");
			}
			if (fs::Exists(SD_PREFIX "/config/sphaira/themes/" + look.Name + ".ini"))
				SetIni(SD_PREFIX "/config/sphaira/config.ini", "config", "theme", "/config/sphaira/themes/" + look.Name + ".ini");

#ifdef __SWITCH__
			// All themes are dark and need the light text of the dark system design.
			if (!original && R_SUCCEEDED(setsysInitialize()))
			{
				setsysSetColorSetId(ColorSetId_Dark);
				setsysExit();
			}
#endif
		}

		Select(Selected);
		Done = true;
		Message = !look.Whole ? "Fertig, sichtbar in hekate" : lock ? "Fertig, sichtbar nach dem Neustart" : "Fertig, der Sperrbildschirm braucht noch einen Patch";
	}
	catch (const std::exception& error)
	{
		fs::cfw::SetFolder(cfw);
		Done = false;
		Message = "Nicht eingeschaltet";
		DialogBlocking(std::string("Das Theme wurde nicht eingeschaltet:\n") + error.what());
	}
}
