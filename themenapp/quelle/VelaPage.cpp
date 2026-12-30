#include "VelaPage.hpp"

#include <cmath>
#include <filesystem>
#include <format>
#include <sstream>

#include "../ViewFunctions.hpp"
#include "../UI/UIManagement.hpp"
#include "../fs.hpp"
#include "../SwitchThemesCommon/Common.hpp"
#include "../SwitchTools/PatchMng.hpp"
#include "ThemeEntry/ThemeEntry.hpp"

namespace
{
	const std::string Root = SD_PREFIX "/config/vela/";
	const std::string Choice = Root + "einstellungen.ini";
	const std::string UltrahandConfig = SD_PREFIX "/config/ultrahand/config.ini";
	const std::vector<std::string> Parts = { "home", "lock", "apps", "set", "news", "user", "psl" };
	const std::string Original = "original"; // Nintendo's home menu and the look hekate comes with.
	const std::vector<std::string> Titles = { "0100000000001000", "0100000000001007", "0100000000001013" };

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

	std::string HomeFolder(const std::string& theme)
	{
		return Root + "home/" + Firmware() + "/" + theme + "/";
	}

	ImU32 Color(const std::string& text)
	{
		auto v = std::stoul(text, nullptr, 16);
		return IM_COL32(v >> 16 & 255, v >> 8 & 255, v & 255, 255);
	}
}

VelaPage::VelaPage() : IPage("Vela Themes")
{
	auto current = GetIni(Choice, "theme");
	std::istringstream list(ReadText(ASSET("vela/themes.txt")));
	std::string line;

	while (std::getline(list, line))
	{
		std::istringstream row(line);
		std::string back, text, soft, accent, onAccent;
		Look look;
		if (!(row >> look.Name >> look.Title >> back >> text >> soft >> accent >> onAccent))
			continue;
		for (auto& value : look.Drift)
			row >> value;
		look.Back = Color(back);
		look.Text = Color(text);
		look.Soft = Color(soft);
		look.Accent = Color(accent);
		look.OnAccent = Color(onAccent);
		look.Wall = std::make_shared<RenderImage>(fs::OpenFile(ASSET("vela/") + look.Name + ".jpg"));
		look.Front = std::make_shared<RenderImage>(fs::OpenFile(ASSET("vela/") + look.Name + ".png"));
		if (look.Name == current)
			Selected = Looks.size();
		Looks.push_back(std::move(look));
	}

	if (Looks.empty())
		throw std::runtime_error("themes.txt");
}

// The background moves exactly like it will in the home menu, see DRIFT in themen.py.
void VelaPage::DrawHome(const Look& look, ImVec2 from, ImVec2 to)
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

	auto draw = ImGui::GetWindowDrawList();
	draw->PushClipRect(from, to, true);
	draw->AddImageQuad(look.Wall->TextureId, corner(-x, -y), corner(x, -y), corner(x, y), corner(-x, y));
	draw->AddImage(look.Front->TextureId, from, to);
	draw->PopClipRect();
}

void VelaPage::Render(int X, int Y)
{
	const auto& look = Looks[Selected];

	ImGui::PushStyleColor(ImGuiCol_WindowBg, look.Back);
	Utils::ImGuiNextFullScreen();
	ImGui::Begin("Vela Themes", nullptr, DefaultWinFlags | ImGuiWindowFlags_NoNav);
	auto draw = ImGui::GetWindowDrawList();

	draw->AddText(font40, 40, { 56, 44 }, look.Text, "Vela Themes");

	// Names on the left, the lock screen of the selected one on the right.
	for (size_t i = 0; i < Looks.size(); i++)
	{
		float y = 136 + i * 80.0f;
		if (i == Selected)
			draw->AddRectFilled({ 40, y }, { 372, y + 72 }, look.Accent);
		draw->AddText(font40, 40, { 60, y + 14 }, i == Selected ? look.OnAccent : look.Text, Looks[i].Title.c_str());

		ImGui::SetCursorPos({ 40, y });
		if (ImGui::InvisibleButton(Looks[i].Name.c_str(), { 332, 72 }))
		{
			Selected = i;
			Done = false;
			Message.clear();
		}
	}
	DrawHome(look, { 412, 148 }, { 1224, 604.75f });
	draw->AddRect({ 412, 148 }, { 1224, 604.75f }, look.Soft);

	auto action = [&](const char* text, float x, bool filled) {
		auto size = font30->CalcTextSizeA(30, FLT_MAX, 0, text);
		ImVec2 from{ x, 636 }, to{ x + size.x + 48, 692 };
		if (filled)
			draw->AddRectFilled(from, to, look.Accent);
		else
			draw->AddRect(from, to, look.Soft, 0, 0, 2);
		draw->AddText(font30, 30, { x + 24, 648 }, filled ? look.OnAccent : look.Text, text);
		ImGui::SetCursorPos(from);
		return std::pair{ ImGui::InvisibleButton(text, { to.x - from.x, to.y - from.y }), to.x + 20 };
	};

	auto [apply, x1] = action("A  Einschalten", 40, !Done);
	auto [reboot, x2] = action("X  Neu starten", x1, Done);
	auto [quit, end] = action("B  Beenden", x2, false);
	TapApply |= apply;
	TapReboot |= reboot;
	TapQuit |= quit;
	(void)end;

	if (!Message.empty())
		draw->AddText(font25, 25, { 412, 56 }, look.Soft, Message.c_str());

	ImGui::End();
	ImGui::PopStyleColor();
}

void VelaPage::Update()
{
	size_t before = Selected;
	if (NAV_DOWN)
		Selected = (Selected + 1) % Looks.size();
	if (NAV_UP)
		Selected = (Selected + Looks.size() - 1) % Looks.size();
	if (before != Selected)
	{
		Done = false;
		Message.clear();
	}

	if (KeyPressed(GLFW_GAMEPAD_BUTTON_A) || TapApply)
		Apply();
	else if (KeyPressed(GLFW_GAMEPAD_BUTTON_X) || TapReboot)
		PlatformReboot();
	else if (KeyPressed(GLFW_GAMEPAD_BUTTON_B) || KeyPressed(GLFW_GAMEPAD_BUTTON_START) || TapQuit)
		App::Quit();

	TapApply = TapReboot = TapQuit = false;
}

void VelaPage::Apply()
{
	const std::string firmware = Firmware();
	const std::string cfw = fs::path::CfwFolder();

	try
	{
		// Since 9.0 the lock screen needs a patch that fits the home menu exactly.
		bool lock = PatchMng::EnsureInstalled() == PatchMng::InstallResult::Ok;

		// All of them at once, so that Ultrahand can switch without this app from now on.
		for (size_t i = 0; i < Looks.size(); i++)
		{
			if (Looks[i].Name == Original)
				continue;

			const auto folder = HomeFolder(Looks[i].Name);
			const auto marker = folder + "fertig";
			const std::string kind = std::string(lock ? "2 " : "1 ") + VER_NUM;
			if (ReadText(marker) == kind)
				continue;

			fs::DeleteDirectory(folder);
			fs::CreateDirectory(folder);
			fs::cfw::SetFolder(folder);

			for (size_t part = 0; part < Parts.size(); part++)
			{
				if (Parts[part] == "lock" && !lock)
					continue;

				DisplayLoading({ std::format("{} wird vorbereitet ({} von {})", Looks[i].Title, i, Looks.size() - 1),
					std::format("Bereich {} von {}. Das passiert nur einmal je Firmware.", part + 1, Parts.size()) });

				// The moving home menu needs the panes of firmware 20.
				const std::string still = Parts[part] == "home" && hos::Version.major < 20 ? "_ruhig" : "";
				auto path = ASSET("vela/") + Looks[i].Name + "_" + Parts[part] + still + ".nxtheme";
				NxEntry entry(path, fs::OpenFile(path));
				if (!entry.CanInstall() || !entry.Install(false))
					throw std::runtime_error(Looks[i].Title + ", " + Parts[part] + ": " + entry.CannotInstallReason);
			}

			fs::cfw::SetFolder(cfw);
			fs::WriteFile(marker, { reinterpret_cast<const u8*>(kind.data()), kind.size() });
		}

		const auto& look = Looks[Selected];
		DisplayLoading(look.Title + " wird eingeschaltet");

		for (const auto& id : Titles)
			fs::DeleteDirectory(cfw + "contents/" + id + "/romfs");
		if (look.Name != Original)
			CopyFolder(HomeFolder(look.Name) + "contents/", cfw + "contents/");

		// hekate, boot logo and installer.
		const auto files = Root + "themes/" + look.Name + "/";
		if (fs::DirectoryExists(files))
			CopyFolder(files, SD_PREFIX "/");
		SetIni(Choice, "vela", "theme", look.Name);
		SetIni(Choice, "vela", "hekate", "komplett");
		SetIni(Choice, "vela", "home", look.Name);

		// Without a theme hekate takes its colors from here.
		const std::string nyx = SD_PREFIX "/bootloader/nyx.ini";
		SetIni(nyx, "config", "themebg", look.Name == Original ? "2d2d2d" : "000000");
		SetIni(nyx, "config", "themecolor", look.Name == Original ? "167" : "22");

		// Ultrahand and Sphaira.
		const std::string own = SD_PREFIX "/config/ultrahand/";
		if (fs::Exists(own + "themes/" + look.Name + ".ini"))
		{
			fs::WriteFile(own + "theme.ini", fs::OpenFile(own + "themes/" + look.Name + ".ini"));
			SetIni(UltrahandConfig, "ultrahand", "current_theme", look.Name);
		}
		const std::string wallpaper = look.Name + ".uaw";
		const bool moving = fs::Exists(own + "wallpapers/" + wallpaper);
		if (moving || look.Name == Original)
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
		if (look.Name != Original && R_SUCCEEDED(setsysInitialize()))
		{
			setsysSetColorSetId(ColorSetId_Dark);
			setsysExit();
		}
#endif

		Done = true;
		Message = lock ? "Fertig, sichtbar nach dem Neustart" : "Fertig, Sperrbildschirm folgt mit dem Patch für " + firmware;
	}
	catch (const std::exception& error)
	{
		fs::cfw::SetFolder(cfw);
		Done = false;
		Message = "Nicht eingeschaltet";
		DialogBlocking(std::string("Das Theme wurde nicht eingeschaltet:\n") + error.what());
	}
}
