#include "Seiten.hpp"

#include <algorithm>
#include <exception>
#include <format>

#include "../fs.hpp"
#include "../SwitchThemesCommon/Common.hpp"
#include "../SwitchThemesCommon/NXTheme.hpp"
#include "../SwitchThemesCommon/Patcher.hpp"
#include "../SwitchThemesCommon/Layouts/Bflyt/Bflyt.hpp"
#include "../SwitchThemesCommon/Layouts/Bflyt/BflytPatcher.hpp"
#include "../SwitchThemesCommon/Layouts/Bflyt/Pic1Pane.hpp"
#include "../SwitchTools/hactool.hpp"

namespace
{
	const std::string Background = "blyt/BgNml.bflyt", Pictures = "timg/__Combined.bntx";
	const std::string Replaced = "NavBg_03^d";

	std::vector<u8> Pack(SARC::SarcData& data)
	{
		const auto packed = SARC::Pack(data);
		return Yaz0::Compress(packed.data, 3, packed.align);
	}

	// The same picture as on the pages of the home menu that NXThemes knows, they share this background.
	bool Picture(SwitchThemesCommon::SzsPatcher& patcher, const std::vector<u8>& picture)
	{
		auto sarc = patcher.GetSarc();
		if (picture.empty() || !sarc.files.count(Background) || !sarc.files.count(Pictures))
			return false;
		BflytFile layout(sarc.files.at(Background));
		if (!layout["P_Bg_00"])
			return false;
		Buffer reader(sarc.files.at(Pictures));
		QuickBntx textures(reader);
		return textures.FindTex(Replaced) && patcher.PatchMainBG(picture);
	}

	// Layouts with a background of their own: a plain area over the whole screen gets the color of the theme.
	bool Color(std::vector<u8>& file, const LayoutPatch& patch)
	{
		const auto look = std::ranges::find(patch.Files, Background, &LayoutFilePatch::FileName);
		if (look == patch.Files.end() || look->Patches.empty())
			return false;
		auto paint = look->Patches.front();

		BflytFile layout(file);
		bool found = false;
		for (auto it = layout.PanesBegin(); it != layout.PanesEnd(); ++it)
		{
			const auto pane = std::dynamic_pointer_cast<Panes::Pic1Pane>(*it);
			if (!pane || (pane->PaneName != "P_Bg" && !pane->PaneName.starts_with("P_Bg_0")) || pane->Size.X < 1280 || pane->Size.Y < 720)
				continue;
			// See-through ones only darken what is behind them.
			if (pane->ColorTopLeft.A != 255 || pane->ColorBottomRight.A != 255)
				continue;
			paint.PaneName = pane->PaneName;
			found |= BflytPatcher(layout).ApplyLayoutPatch({ paint });
		}
		if (found)
			file = layout.SaveFile();
		return found;
	}
}

std::vector<u8> SeiteAnpassen(const std::vector<u8>& szs, const std::string& json, const std::vector<u8>& picture, std::string& report)
{
	auto sarc = SARC::Unpack(Yaz0::Decompress(szs));
	auto patch = Patches::LoadLayout(json);

	std::vector<std::string> names;
	for (const auto& [name, data] : sarc.files)
		if (name.starts_with("blyt/"))
			names.push_back(name.substr(5, name.size() - 11));
	std::ranges::sort(names);
	for (const auto& name : names)
		report += " " + name;
	report += "\n";

	// The color is only for what the picture does not cover.
	auto rest = patch;
	std::erase_if(rest.Files, [](const auto& file) { return file.FileName == Background; });
	bool changed = std::ranges::any_of(rest.Files, [&](const auto& file) { return sarc.files.count(file.FileName) != 0; });

	SARC::SarcData done;
	bool covered = false;
	try
	{
		SwitchThemesCommon::SzsPatcher patcher(sarc);
		if ((covered = Picture(patcher, picture)))
		{
			patcher.PatchLayouts(rest, "");
			done = patcher.GetFinalSarc();
		}
	}
	catch (const std::exception& error)
	{
		report += std::string("  Bild: ") + error.what() + "\n";
		covered = false;
	}
	if (!covered)
	{
		SwitchThemesCommon::SzsPatcher patcher(sarc);
		patcher.PatchLayouts(rest, "");
		done = patcher.GetFinalSarc();
	}

	size_t colored = 0;
	for (auto& [name, data] : done.files)
		if (name.starts_with("blyt/") && name.ends_with(".bflyt") && !(covered && name == Background))
			colored += Color(data, patch);
	report += std::format("  Bild {}, Farbe {}, geändert {}\n", covered, colored, changed || covered || colored);
	if (!changed && !covered && !colored)
		return {};
	return Pack(done);
}

bool SeiteBereiten(u64 title, const std::string& path, const std::string& folder, std::string& report)
{
	// The page has the usual background, so the rule for it fits here too. It is the last one, what NXThemes
	// knows itself comes first.
	if (Patches::DefaultTemplates.back().PatchIdentifier != "velaSeite")
		Patches::DefaultTemplates.push_back({
			.TemplateName = "page", .SzsName = "", .TitleId = "", .FirmName = "",
			.FnameIdentifier = { Background }, .FnameNotIdentifier = {},
			.MainLayoutName = Background, .MaintextureName = Replaced, .PatchIdentifier = "velaSeite",
			.targetPanels = { "P_Bg_00" }, .SecondaryTexReplace = "White1x1A0^t", .NXThemeName = "" });

	const auto theme = NxTheme::TryLoad(fs::OpenFile(path));
	const auto& json = theme.files.at("layout.json");
	const auto& picture = theme.files.at("image.dds");

	const auto id = ThemeTargetInfo::TitleIdToString(title);
	const std::string target = folder + "contents/" + id + "/romfs/lyt/";
	bool any = false;
	for (const auto& [name, data] : hactool::ExtractFolder(title, "/lyt/"))
	{
		if (!name.ends_with(".szs"))
			continue;
		report += id + name + ":";
		const auto made = SeiteAnpassen(data, std::string(json.begin(), json.end()), picture, report);
		if (made.empty())
			continue;
		fs::theme::CreateStructure(id);
		fs::WriteFile(target + fs::GetFileName(name), made);
		any = true;
	}
	// hekate looks at this file for the age of the theme, see rescue.c.
	const u8 mark = '1';
	if (any)
		fs::WriteFile(target + "vela", { &mark, 1 });
	return any;
}
