#pragma once
#include <array>
#include <memory>
#include <string>
#include <vector>

#include "../UI/UI.hpp"
#include "Bewegung.hpp"
#include "Leben.hpp"

// Shows the themes of the package, explains them and switches all of their parts at once: home menu, hekate,
// boot logo, Ultrahand and Sphaira. Only the selected theme is loaded and prepared. The files for the home
// menu are made here, on the console, because they contain parts of the firmware.
class VelaPage : public IPage
{
	public:
		VelaPage();

		void Render(int X, int Y) override;
		void Update() override;

	private:
		enum Tab { Home, Hekate, Info, Tabs };

		struct Look
		{
			std::string Name, Title;
			bool Whole; // Not only for hekate.
			ImU32 Back, Text, Soft, Accent, OnAccent;
			std::array<float, 7> Drift; // Seconds, x, y, degrees, size, change of width and height.

			// Read when the theme is shown for the first time.
			bool Ready = false;
			ImageRef Wall, Front, Slim, Sheet, Boot;
			std::shared_ptr<Leben> Scene;
			std::vector<std::string> About;
		};

		std::vector<Look> Looks;
		std::unique_ptr<Bewegung> Moving; // hekate's home page of the selected theme.
		double MoveAt = 0; // When to load it, so that nobody waits while scrolling through the list.
		size_t Selected = 0, Shown = Home;
		float Rolled = -1; // How far the list has moved up, below zero before the first picture.
		bool Asked = false; // Whether the last crash report was looked for.
		bool Animated = false, Offline = false; // Like hekate, and without what needs Nintendo's servers.
		bool Sounds = true, Done = false, Loaded = false;
		std::string Stand, Active, ActiveHekate, Message;
		int Tapped = -1; // Button on the screen, see the actions in Render.

		bool Fits(size_t tab) const;
		void Select(size_t index);
		void Change(int step);
		std::string Kind() const;
		void Choose(bool animated, bool offline);
		void Apply();
		void Prepare(const Look& look, const std::string& folder, bool lock);
		void DrawHome(const Look& look, ImVec2 from, ImVec2 to) const;
};
