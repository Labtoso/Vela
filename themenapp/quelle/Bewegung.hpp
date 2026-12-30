#pragma once
#include <vector>

#include "../UI/UI.hpp"

// Plays the moving home page of hekate as a preview. Same format as nyx/motion.c, see bewegung.py.
class Bewegung
{
	public:
		// Takes the archive <theme>_hekate.zip. Throws if it is damaged.
		explicit Bewegung(const std::vector<u8>& archive);
		~Bewegung();
		Bewegung(const Bewegung&) = delete;
		Bewegung& operator=(const Bewegung&) = delete;

		// The picture that belongs to this moment.
		ImTextureID Bild(double seconds);

	private:
		bool Step(u32 number);
		u32 Word(size_t at) const;

		std::vector<u8> File;
		std::vector<u32> Pixels;
		int Width = 0, Height = 0;
		u32 Frames = 0, Period = 0, Frame = 0;
		double Next = 0;
		bool Broken = false;
		unsigned int Texture = 0;
};
