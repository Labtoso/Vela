#pragma once
#include <array>
#include <string>
#include <string_view>
#include <vector>

#include "../SwitchThemesCommon/SarcLib/Sarc.hpp"
#include "../UI/UI.hpp"

// The moving background of the home menu, written by leben.py. The home menu can not play videos, so the
// picture is made of flat pieces cut out of one sheet and every piece has its own movement.
class Leben
{
	public:
		Leben(std::string_view json);

		// Adds the pieces and their movement to the unpacked ResidentMenu.szs. The sheet has to be the
		// background image already. Throws if the menu of this firmware is built differently.
		void Einbauen(SARC::SarcData& menu, const std::string& texture) const;

		// Packs the menu, the animations share what they have in common. The home menu has little memory left.
		static SARC::PackedSarc Packen(SARC::SarcData& menu);

		// Draws the same picture in this app.
		void Zeichnen(ImDrawList* draw, ImTextureID sheet, ImVec2 from, ImVec2 to, double seconds) const;

	private:
		struct Key { float Frame, Value, Slope; };
		enum Move { X, Y, Turn, Wide, High, Alpha, Moves };

		struct Part
		{
			int Parent;
			float Width, Height;
			int OriginX, OriginY; // 0 middle, 1 left or top, 2 right or bottom.
			ImU32 Color;
			bool Drawn;
			std::array<float, 4> Cell; // Left, top, right, bottom in the sheet.
			std::array<std::vector<Key>, Moves> Tracks; // One key: does not move.
		};

		static float At(const std::vector<Key>& track, float frame);

		std::vector<Part> Parts;
		std::array<float, 4> White;
		ImU32 Back;
		float Loop;
		int Rounds;
};
