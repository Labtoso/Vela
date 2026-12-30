#pragma once
#include <string>

// What a prepared home menu depends on.
struct HomeWahl
{
	std::string Name, Title, Kind, Stand;
	bool Lock = true, Sounds = true;
};

// Makes the files for the home menu from Nintendo's files on this console. Does nothing if folder already holds them.
// source holds <name>_<part>.nxtheme and klang/<name>/*.wav. Throws if something does not fit.
void HomeBereiten(const HomeWahl& wahl, const std::string& source, const std::string& folder);
