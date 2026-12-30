#include "Bewegung.hpp"

#include <algorithm>
#include <cstring>
#include <stdexcept>

#include "../UI/glad.h"
#include "../SwitchThemesCommon/NXTheme.hpp"
#include "../../Libs/SOIL2/SOIL2.h"

namespace
{
	constexpr u32 Magic = 0x564F4D56;
	constexpr size_t Head = 16, Palette = 256 * 4;
	constexpr u16 End = 0xFFFF;
}

u32 Bewegung::Word(size_t at) const
{
	u32 value;
	std::memcpy(&value, File.data() + at, sizeof(value));
	return value;
}

Bewegung::Bewegung(const std::vector<u8>& archive)
{
	auto unpacked = zip::Extract(archive);
	if (std::holds_alternative<std::string>(unpacked))
		throw std::runtime_error(std::get<std::string>(unpacked));
	auto& files = std::get<FileContainer>(unpacked);
	if (!files.count("home.anim") || !files.count("bild.png"))
		throw std::runtime_error("home.anim");
	File = std::move(files.at("home.anim"));

	if (File.size() < Head + Palette || Word(0) != Magic || Word(8) != File.size())
		throw std::runtime_error("home.anim");
	Frames = Word(4);
	Period = std::max(Word(12), 20u);
	if (Frames < 2 || Frames > 1024 || File.size() < Head + Palette + Frames * 4)
		throw std::runtime_error("home.anim");

	const auto& picture = files.at("bild.png");
	int channels = 0;
	auto image = SOIL_load_image_from_memory(picture.data(), picture.size(), &Width, &Height, &channels, 4);
	if (!image)
		throw std::runtime_error("bild.png");
	Pixels.resize((size_t)Width * Height);
	std::memcpy(Pixels.data(), image, Pixels.size() * 4);
	SOIL_free_image_data(image);

	// The file has blue first, the texture red.
	for (size_t i = 0; i < 256; i++)
	{
		u8* color = File.data() + Head + i * 4;
		std::swap(color[0], color[2]);
		color[3] = 255;
	}

	GLint before = 0;
	glGetIntegerv(GL_TEXTURE_BINDING_2D, &before);
	glGenTextures(1, &Texture);
	glBindTexture(GL_TEXTURE_2D, Texture);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, Width, Height, 0, GL_RGBA, GL_UNSIGNED_BYTE, Pixels.data());
	glBindTexture(GL_TEXTURE_2D, before);
}

Bewegung::~Bewegung()
{
	if (Texture)
		glDeleteTextures(1, &Texture);
}

bool Bewegung::Step(u32 number)
{
	size_t at = Word(Head + Palette + number * 4);
	auto half = [&](u16& value) {
		if (at + 2 > File.size())
			return false;
		std::memcpy(&value, File.data() + at, 2);
		at += 2;
		return true;
	};

	for (u16 line, spans; half(line);)
	{
		if (line == End)
			return true;
		if (line >= Height || !half(spans))
			return false;
		for (u16 x, length; spans; spans--)
		{
			if (!half(x) || !half(length) || x + length > Width || at + length > File.size())
				return false;
			u32* to = Pixels.data() + (size_t)line * Width + x;
			for (size_t i = 0; i < length; i++)
				std::memcpy(to + i, File.data() + Head + File[at + i] * 4, 4);
			at += (length + 1) & ~1;
		}
	}
	return false;
}

ImTextureID Bewegung::Bild(double seconds)
{
	const double period = Period / 1000.0;
	if (!Next || seconds - Next > 0.5) // Just started or not visible for a while, simply go on from here.
		Next = seconds + (Next ? 0 : period);

	bool moved = false;
	for (; !Broken && seconds >= Next; Next += period)
	{
		Frame = (Frame + 1) % Frames;
		Broken = !Step(Frame);
		moved = true;
	}
	if (moved)
	{
		GLint before = 0;
		glGetIntegerv(GL_TEXTURE_BINDING_2D, &before);
		glBindTexture(GL_TEXTURE_2D, Texture);
		glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, Width, Height, GL_RGBA, GL_UNSIGNED_BYTE, Pixels.data());
		glBindTexture(GL_TEXTURE_2D, before);
	}
	return (ImTextureID)(uintptr_t)Texture;
}
