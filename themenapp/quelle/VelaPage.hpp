#pragma once
#include <array>
#include <string>
#include <vector>

#include "../UI/UI.hpp"

// Shows the themes of the package and switches all of them at once: home menu, hekate, boot logo,
// Ultrahand and Sphaira. The files for the home menu are made here, on the console, because they
// contain parts of the firmware.
class VelaPage : public IPage
{
	public:
		VelaPage();

		void Render(int X, int Y) override;
		void Update() override;

	private:
		struct Look
		{
			std::string Name, Title;
			ImU32 Back, Text, Soft, Accent, OnAccent;
			std::array<float, 7> Drift{ 1, 0, 0, 0, 1, 0, 0 }; // Seconds, x, y, degrees, size, change of width and height.
			ImageRef Wall, Front;
		};

		std::vector<Look> Looks;
		size_t Selected = 0;
		bool Done = false;
		std::string Message;
		bool TapApply = false, TapReboot = false, TapQuit = false;

		void Apply();
		static void DrawHome(const Look& look, ImVec2 from, ImVec2 to);
};
