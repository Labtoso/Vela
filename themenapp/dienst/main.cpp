// vela-home: puts the chosen theme on the home menu without anyone opening the app.
// It runs once at every start of the system, looks whether something is to be done and leaves. It makes the
// files in the background after the first installation, and again after a firmware update if the theme from
// Vela Themes was in use until then. They show from the next start on. The home menu never waits for it.
// Whatever else the user puts on the home menu, or takes from it, stays that way.
#include <switch.h>

#include <ctime>
#include <exception>
#include <filesystem>
#include <format>
#include <functional>
#include <initializer_list>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "fs.hpp"
#include "Dialogs.hpp"
#include "Pages/Bereit.hpp"
#include "SwitchThemesCommon/Common.hpp"
#include "SwitchTools/PatchMng.hpp"
#include "UI/UI.hpp"
#include "UI/DialogPages.hpp"

extern "C"
{
	u32 __nx_applet_type = AppletType_None;
	u32 __nx_fs_num_sessions = 1;
	extern char* fake_heap_start;
	extern char* fake_heap_end;

	// Little memory for the look around, more only when there is work.
	void __libnx_initheap()
	{
		void* start = nullptr;
		if (R_FAILED(svcSetHeapSize(&start, 4 << 20)))
			svcExitProcess();
		fake_heap_start = static_cast<char*>(start);
		fake_heap_end = fake_heap_start + (4 << 20);
	}

	// Whatever goes wrong here must not stop the console.
	alignas(16) u8 __nx_exception_stack[0x1000];
	u64 __nx_exception_stack_size = sizeof(__nx_exception_stack);
	void __libnx_exception_handler(ThreadExceptionDump*)
	{
		svcExitProcess();
	}

	void __appInit()
	{
		if (R_FAILED(smInitialize()) || R_FAILED(fsInitialize()) || R_FAILED(fsdevMountSdmc()) || R_FAILED(setsysInitialize()))
			svcExitProcess();
		SetSysFirmwareVersion version;
		if (R_FAILED(setsysGetFirmwareVersion(&version)))
			svcExitProcess();
		hosversionSet(MAKEHOSVERSION(version.major, version.minor, version.micro));
		hos::Version = { version.major, version.minor, version.micro };
		std::copy_n(reinterpret_cast<const u8*>(version.version_hash), hos::VersionHash.size(), hos::VersionHash.begin());
	}

	void __appExit()
	{
		setsysExit();
		fsdevUnmountAll();
		fsExit();
		smExit();
	}
}

namespace
{
	const std::string Root = SD_PREFIX "/config/vela/";
	const std::string Attempt = Root + "home/versuch";
	const std::string Menu = SD_PREFIX "/atmosphere/contents/0100000000001000/romfs/lyt/ResidentMenu.szs";
	// What this service knows about the home menu:
	//   (no file)      nothing yet, first start after the installation
	//   neu            hekate has removed broken files of an earlier version, make them again
	//   abgestuerzt    the home menu crashed with it, hekate has set the files aside: make it without the
	//                  animation, or the plain layout if it had none
	//   eigen <fw>     the theme from Vela Themes, made for this firmware
	//   fremd          the user's own choice
	const std::string State = Root + "home/zustand";
	// Only an update brings this file.
	const std::string Updated = Root + "home/update";
	const std::vector<std::string> Titles = { "0100000000001000", "0100000000001007", "0100000000001013", "0100000000001003" };

	std::string Log;

	std::string ReadText(const std::string& path)
	{
		if (!fs::Exists(path))
			return "";
		const auto data = fs::OpenFile(path);
		return std::string(data.begin(), data.end());
	}

	void WriteText(const std::string& path, const std::string& text)
	{
		fs::CreateDirectory(fs::GetParentDir(path));
		fs::WriteFile(path, { reinterpret_cast<const u8*>(text.data()), text.size() });
	}

	std::string Setting(const std::string& settings, const std::string& key)
	{
		std::istringstream in(settings);
		for (std::string line; std::getline(in, line);)
			if (line.starts_with(key + "="))
				return line.substr(key.size() + 1, line.find_last_not_of("\r ") - key.size());
		return "";
	}

	void Note(const std::string& text)
	{
		Log += text + "\n";
		WriteText(Root + "home/protokoll.txt", Log);
	}

	size_t MoreMemory()
	{
		for (const size_t size : { 128u, 96u, 64u, 48u })
		{
			void* start = nullptr;
			if (R_SUCCEEDED(svcSetHeapSize(&start, size << 20)))
			{
				fake_heap_end = static_cast<char*>(start) + (size << 20);
				return size;
			}
		}
		return 4;
	}

	void CopyFolder(const std::string& from, const std::string& to)
	{
		fs::CreateDirectory(to);
		for (auto& entry : std::filesystem::directory_iterator(from))
		{
			const auto name = fs::GetFileName(entry.path().string());
			if (entry.is_directory())
				CopyFolder(from + name + "/", to + name + "/");
			else
				fs::WriteFile(to + name, fs::OpenFile(from + name));
		}
	}

	// Ultrahand shows files from this folder as a message.
	void Tell(const std::string& text)
	{
		const auto path = std::format(SD_PREFIX "/config/ultrahand/notifications/Vela-{}", armGetSystemTick());
		WriteText(path + ".tmp", "{\"title\":\"Vela\",\"text\":\"" + text + "\",\"duration\":8000,\"live\":false}");
		std::filesystem::rename(path + ".tmp", path + ".notify");
	}

	// Whether the home menu shows the files that were made from this theme.
	bool Ours(const std::string& firmware, const std::string& name)
	{
		std::error_code error;
		const auto own = std::filesystem::file_size(Root + "home/" + firmware + "/" + name + "/contents/0100000000001000/romfs/lyt/ResidentMenu.szs", error);
		if (error)
			return false;
		return own == std::filesystem::file_size(Menu, error) && !error;
	}

	void Remember(const std::string& before, const std::string& now)
	{
		if (now != before)
			WriteText(State, now);
	}

	void Work()
	{
		const auto settings = ReadText(Root + "einstellungen.ini");
		const auto name = Setting(settings, "theme"), source = Root + "home/quelle/" + name + "/";
		const auto version = std::format("{}.{}.{}", hos::Version.major, hos::Version.minor, hos::Version.micro);
		const auto state = ReadText(State), now = "eigen " + version;

		if (name.empty() || name == "original")
			return Remember(state, "fremd");
		if (fs::Exists(Menu))
		{
			if (Ours(version, name))
				Remember(state, now);
			// After a firmware update another service takes the old files away, maybe only after this look.
			else if (!state.starts_with("eigen ") || !Ours(state.substr(6), name))
				Remember(state, "fremd");
			return;
		}
		// The theme is gone although the firmware is the same: The user or hekate has switched it off.
		if (state == "fremd" || state == now || (state.empty() && fs::Exists(Updated)))
			return Remember(state, "fremd");
		if (!fs::Exists(source + "stand"))
			return;

		const bool crashed = state == "abgestuerzt";
		const std::string chosen = Setting(settings, "fassung"), last = crashed ? ReadText(Attempt) : "";
		std::string kind = chosen == "schlank" || chosen == "hekate" || chosen == "hekate_schlank" ? chosen : "treibend";
		if (crashed)
			kind = last.find(" hekate_schlank ") != std::string::npos ? "schlank" : last.find(" hekate ") != std::string::npos ? "treibend" : "sicher";
		HomeWahl wahl{ name, name, kind, ReadText(source + "stand") };
		wahl.Sounds = !crashed && Setting(settings, "toene") == "1";

		// The same try at most twice, and never again once it went through. A theme that hekate switched off
		// after a crash therefore stays off.
		const auto key = std::format("{} {} {} {}", version, wahl.Name, wahl.Kind, wahl.Stand);
		const auto before = ReadText(Attempt);
		if (before == key + " fertig" || before == key + " 2")
			return;
		WriteText(Attempt, key + (before == key + " 1" ? " 2" : " 1"));

		// The start of the console comes first.
		svcSleepThread(15'000'000'000ull);
		const auto memory = MoreMemory();
		Note(std::format("Firmware {}, Theme {} {}, {} MB", version, wahl.Name, wahl.Kind, memory));

		const std::string cfw = SD_PREFIX "/atmosphere/", folder = Root + "home/" + version + "/" + name + "/";
		fs::cfw::SetFolder(cfw);
		wahl.Lock = PatchMng::Init() && PatchMng::EnsureInstalled() == PatchMng::InstallResult::Ok;
		Note(wahl.Lock ? "Sperrbildschirm: ja" : "Sperrbildschirm: kein Patch");
		HomeBereiten(wahl, source, folder);

		fs::cfw::SetFolder(cfw);
		for (const auto& id : Titles)
		{
			// Under another name until everything is there, in case the console is switched off meanwhile.
			const std::string from = folder + "contents/" + id, to = cfw + "contents/" + id;
			// After a firmware update the pages outside of the home menu still have the files for the old one.
			if (state.starts_with("eigen ") && id != Titles.front() && fs::Exists(Root + "home/" + state.substr(6) + "/" + name + "/contents/" + id))
				fs::DeleteDirectory(to + "/romfs");
			if (!fs::Exists(from + "/romfs") || fs::Exists(to + "/romfs"))
				continue;
			fs::DeleteDirectory(to + "/romfs_neu");
			CopyFolder(from + "/romfs/", to + "/romfs_neu/");
			for (const char* file : { "/fsmitm.flag", "/version_hash.bin" })
				if (fs::Exists(from + file))
					fs::WriteFile(to + file, fs::OpenFile(from + file));
			std::filesystem::rename(to + "/romfs_neu", to + "/romfs");
		}
		WriteText(Attempt, key + " fertig");
		WriteText(State, now);
		// The themes are dark and need the light text of the dark system design.
		setsysSetColorSetId(ColorSetId_Dark);
		Note("fertig");
		Tell("Das Theme ist bereit. Sichtbar nach dem nächsten Neustart.");
	}
}

// The parts of the app that this uses report through its pages. Here they go into the log.
void DisplayLoading(const std::string& msg) { Note(msg); }
void DisplayLoading(std::initializer_list<std::string> lines) { for (const auto& line : lines) Note(line); }
void DialogBlocking(const std::string& msg) { throw std::runtime_error(msg); }
void Dialog(const std::string& msg) { Note(msg); }
void PushFunction(const std::function<void()>&) { }
void PushPage(IUIControlObj*) { }
void PopPage(IUIControlObj*) { }
void PushPageBlocking(IUIControlObj*) { }

int main()
{
	std::set_terminate([] { svcExitProcess(); });
	try
	{
		Work();
	}
	catch (const std::exception& error)
	{
		try
		{
			Note(std::string("Fehler: ") + error.what());
		}
		catch (...)
		{
		}
	}
	return 0;
}
