#pragma once
#include <string>

// Builds the home menu's sound archive for one theme. "source" is qlaunch.bfsar as the console has it,
// "sounds" the theme's folder with the WAV files named in Klang.cpp, "target" the file to write.
//
// Only sample data (and the ADPCM coefficients that belong to it) changes. Size, tables and names stay as
// they are. Whatever the code does not understand keeps its original sound. Returns false if nothing could
// be written; then there is no target file. Never throws, draws nothing, needs less than 1 MB of memory.
// "log" is an optional text file that lists every sound and the tone it got.
bool KlangEinbauen(const std::string& source, const std::string& sounds, const std::string& target, const std::string& log = "");
