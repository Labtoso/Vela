#pragma once
#include <string>
#include <vector>

#include "../SwitchThemesCommon/MyTypes.h"

// Pages that are programs of their own, such as the one for the controllers. NXThemes does not know them, so
// nobody tells which files they have on this firmware. This goes through all of them and changes what it finds.
// report gets the names of the files and layouts, without anything of their content.

// One layout archive. Empty if there was nothing to change in it.
std::vector<u8> SeiteAnpassen(const std::vector<u8>& szs, const std::string& json, const std::vector<u8>& picture, std::string& report);

// All layout archives of a program. They go to folder/contents, as for the home menu. True if there is one.
bool SeiteBereiten(u64 title, const std::string& theme, const std::string& folder, std::string& report);
