#include "Bereit.hpp"

#include <format>
#include <stdexcept>
#include <vector>

#include "../ViewFunctions.hpp"
#include "../fs.hpp"
#include "../SwitchThemesCommon/Common.hpp"
#include "../SwitchTools/hactool.hpp"
#include "ThemeEntry/ThemeEntry.hpp"
#include "Klang.hpp"
#include "Seiten.hpp"

namespace
{
	const std::vector<std::string> Parts = { "home", "lock", "apps", "set", "news", "user", "psl" };
}

void HomeBereiten(const HomeWahl& wahl, const std::string& source, const std::string& folder)
{
	const std::string kind = std::format("{} {} {} {} {}", wahl.Stand, wahl.Kind, wahl.Lock, wahl.Sounds, VER_NUM);
	if (fs::Exists(folder + "fertig"))
	{
		const auto made = fs::OpenFile(folder + "fertig");
		if (std::string(made.begin(), made.end()) == kind)
			return;
	}

	fs::DeleteDirectory(folder);
	fs::CreateDirectory(folder);
	fs::cfw::SetFolder(folder);

	for (size_t part = 0; part < Parts.size(); part++)
	{
		// After a crash only the home menu itself, without anything that is new in it.
		if ((Parts[part] == "lock" && !wahl.Lock) || (part && wahl.Kind == "sicher"))
			continue;

		DisplayLoading({ wahl.Title + " wird vorbereitet", std::format("Bereich {} von {}", part + 1, Parts.size()) });

		// The moving home menu needs the panes of firmware 20.
		std::string name = Parts[part];
		if (name == "home")
			name += hos::Version.major < 20 ? "_ruhig" : "_" + wahl.Kind;
		const auto path = source + wahl.Name + "_" + name + ".nxtheme";
		NxEntry entry(path, fs::OpenFile(path));
		if (!entry.CanInstall() || !entry.Install(false))
			throw std::runtime_error(Parts[part] + ": " + entry.CannotInstallReason);
	}

	// The page for the controllers. Without it the theme still works.
	if (const auto path = source + wahl.Name + "_controller.nxtheme"; wahl.Kind != "sicher" && fs::Exists(path))
	{
		DisplayLoading({ wahl.Title + " wird vorbereitet", "Controller" });
		const std::string made = folder + "contents/0100000000001003";
		std::string report;
		try
		{
			SeiteBereiten(0x0100000000001003, path, folder, report);
		}
		catch (const std::exception& error)
		{
			report += std::string("Fehler: ") + error.what() + "\n";
			if (fs::Exists(made))
				fs::DeleteDirectory(made);
		}
		fs::WriteFile(SD_PREFIX "/config/vela/home/seiten.txt", { reinterpret_cast<const u8*>(report.data()), report.size() });
	}

	if (wahl.Sounds)
	{
		DisplayLoading({ wahl.Title + " wird vorbereitet", "Klänge" });
		const std::string inside = "/sound/qlaunch.bfsar", original = folder + "qlaunch.bfsar", target = folder + "contents/0100000000001000/romfs/sound/";
		// Without its sounds the theme still works, so nothing here stops it.
		try
		{
			auto files = hactool::ExtractFiles(ThemeTargetInfo::QlaunchID, { inside });
			if (files.count(inside))
			{
				fs::WriteFile(original, files.at(inside));
				fs::CreateDirectory(target);
				if (!KlangEinbauen(original, source + "klang/" + wahl.Name, target + "qlaunch.bfsar", SD_PREFIX "/config/vela/home/klang.txt"))
					fs::DeleteDirectory(target);
			}
		}
		catch (const std::exception& error)
		{
			LOGf("Sounds: %s\n", error.what());
			fs::DeleteDirectory(target);
		}
		if (fs::Exists(original))
			fs::Delete(original);
	}
	fs::WriteFile(folder + "fertig", { reinterpret_cast<const u8*>(kind.data()), kind.size() });
}
