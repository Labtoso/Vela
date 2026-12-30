#pragma once
#include <string>

// Loads the files of one theme from the latest release and unpacks them. Only pictures, sounds and settings
// of themes are accepted, everything else in the archive is refused. Throws a message for the user.
void ThemeLaden(const std::string& name, const std::string& title);
