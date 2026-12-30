#include "Laden.hpp"

#include <chrono>
#include <format>
#include <regex>
#include <stdexcept>
#include <vector>

#include <curl/curl.h>

#include "../ViewFunctions.hpp"
#include "../fs.hpp"
#include "../Version.hpp"
#include "../SwitchThemesCommon/NXTheme.hpp"

namespace
{
	constexpr size_t Limit = 64 << 20;

	struct Download
	{
		std::string Title;
		std::vector<u8> Data;
		std::chrono::steady_clock::time_point Shown;
	};

	size_t Receive(char* data, size_t size, size_t count, void* target)
	{
		auto& own = static_cast<Download*>(target)->Data;
		if (own.size() + size * count > Limit)
			return 0;
		own.insert(own.end(), data, data + size * count);
		return size * count;
	}

	int Progress(void* target, curl_off_t total, curl_off_t now, curl_off_t, curl_off_t)
	{
		auto& own = *static_cast<Download*>(target);
		const auto time = std::chrono::steady_clock::now();
		if (total > 100000 && time - own.Shown > std::chrono::milliseconds(200))
		{
			own.Shown = time;
			DisplayLoading({ own.Title + " wird geladen", std::format("{:.1f} von {:.1f} MB", now / 1e6, total / 1e6) });
		}
		return 0;
	}

	CURLcode Get(const std::string& url, Download& target, long& status, bool verify)
	{
		CURL* curl = curl_easy_init();
		if (!curl)
			throw std::runtime_error("Kein Speicher für den Download frei.");
		target.Data.clear();
		curl_easy_setopt(curl, CURLOPT_URL, url.c_str());
		curl_easy_setopt(curl, CURLOPT_SSL_VERIFYPEER, verify ? 1L : 0L);
		curl_easy_setopt(curl, CURLOPT_SSL_VERIFYHOST, verify ? 2L : 0L);
		curl_easy_setopt(curl, CURLOPT_FOLLOWLOCATION, 1L);
		curl_easy_setopt(curl, CURLOPT_USERAGENT, "Vela-Themes");
		curl_easy_setopt(curl, CURLOPT_CONNECTTIMEOUT, 20L);
		curl_easy_setopt(curl, CURLOPT_LOW_SPEED_LIMIT, 1000L);
		curl_easy_setopt(curl, CURLOPT_LOW_SPEED_TIME, 20L);
		curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, Receive);
		curl_easy_setopt(curl, CURLOPT_WRITEDATA, &target);
		curl_easy_setopt(curl, CURLOPT_NOPROGRESS, 0L);
		curl_easy_setopt(curl, CURLOPT_XFERINFOFUNCTION, Progress);
		curl_easy_setopt(curl, CURLOPT_XFERINFODATA, &target);
		const auto result = curl_easy_perform(curl);
		curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &status);
		curl_easy_cleanup(curl);
		return result;
	}
}

void ThemeLaden(const std::string& name, const std::string& title)
{
	DisplayLoading({ title + " wird geladen", "Verbindung wird aufgebaut" });

	Download file{ title };
	long status = 0;
	const std::string url = "https://github.com/Labtoso/Vela/releases/latest/download/Theme-" + name + ".zip";
	auto result = Get(url, file, status, true);
	// The console only knows the certificates of its firmware. The check of the paths below still holds.
	if (result == CURLE_PEER_FAILED_VERIFICATION || result == CURLE_SSL_CONNECT_ERROR || result == CURLE_SSL_CACERT_BADFILE)
		result = Get(url, file, status, false);
	if (result != CURLE_OK)
		throw std::runtime_error(std::format("Der Download ist abgebrochen. Bitte WLAN prüfen.\n({})", curl_easy_strerror(result)));
	if (status != 200)
		throw std::runtime_error(std::format("Das Theme liegt gerade nicht bereit. Bitte in ein paar Minuten noch einmal.\n(Antwort {})", status));

	DisplayLoading(title + " wird entpackt");
	if (!zip::IsZip(file.Data))
		throw std::runtime_error("Die geladene Datei ist beschädigt. Bitte noch einmal.");
	auto unpacked = zip::Extract(file.Data);
	if (std::holds_alternative<std::string>(unpacked))
		throw std::runtime_error("Die geladene Datei ist beschädigt. Bitte noch einmal.");
	auto& files = std::get<FileContainer>(unpacked);

	const std::string own = "config/vela/(themes|hekate)/" + name + "/";
	const std::regex allowed(own + "(config/vela/theme_stand|config/vela/installer\\.bin|bootloader/bootlogo\\.bmp|bootloader/res/[A-Za-z0-9_-]+\\.(bmp|bin|ini|anim)"
		"|atmosphere/exefs_patches/bootlogo/[0-9A-F]+\\.ips)|config/(ultrahand|sphaira)/themes/" + name + "\\.ini|config/ultrahand/wallpapers/" + name + "\\.uaw");
	std::string stand;
	for (const auto& [path, data] : files)
	{
		if (!std::regex_match(path, allowed))
			throw std::runtime_error("Unerwartete Datei im Theme: " + path);
		if (path.ends_with("/theme_stand"))
			stand = path;
	}
	if (stand.empty())
		throw std::runtime_error("Das geladene Theme ist unvollständig.");

	// The marker comes last. Without it the theme is loaded again.
	const std::string root = SD_PREFIX "/";
	if (fs::Exists(root + stand))
		fs::Delete(root + stand);
	for (const auto& [path, data] : files)
		if (path != stand)
		{
			fs::CreateDirectory(fs::GetParentDir(root + path));
			fs::WriteFile(root + path, data);
		}
	fs::CreateDirectory(fs::GetParentDir(root + stand));
	fs::WriteFile(root + stand, files.at(stand));
}
