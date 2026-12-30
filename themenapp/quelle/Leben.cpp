#include "Leben.hpp"

#include <algorithm>
#include <cmath>
#include <format>
#include <map>
#include <stdexcept>

#include "../UI/imgui/imgui_internal.h"
#include "../SwitchThemesCommon/json.hpp"
#include "../SwitchThemesCommon/Layouts/Bflan.hpp"
#include "../SwitchThemesCommon/Layouts/Bflyt/Bflyt.hpp"
#include "../SwitchThemesCommon/Layouts/Bflyt/BflytPatcher.hpp"
#include "../SwitchThemesCommon/Layouts/Bflyt/Grp1Pane.hpp"
#include "../SwitchThemesCommon/Layouts/Bflyt/Pic1Pane.hpp"

namespace
{
	const std::string Menu = "blyt/RdtBase.bflyt", Wall = "blyt/BgNml.bflyt", Behind = "L_BgNml", Root = "Vela_Leben";
	constexpr std::array<u8, 6> Targets = { 0, 1, 5, 6, 7, 16 };
	constexpr u8 PaneAlpha = 16;
	constexpr u16 Longest = 64000; // Frames

	std::string NameOf(size_t part)
	{
		return std::format("Vela_{:03}", part);
	}

	struct PaneData
	{
		std::string Name;
		float X = 0, Y = 0, Turn = 0, Wide = 1, High = 1, Width = 1, Height = 1, Alpha = 255;
		int OriginX = 0, OriginY = 0;
	};

	// The part every kind of pane has in common.
	Buffer NewPane(const PaneData& pane, u32 extra)
	{
		Buffer bin;
		bin.ByteOrder = Endianness::LittleEndian;
		bin.Write(u32(8 + 0x4C + extra));
		bin.Write(u8(0x03)); // Visible, passes its opacity on.
		bin.Write(u8(pane.OriginX << 6 | pane.OriginY << 4));
		bin.Write(u8(std::clamp(pane.Alpha, 0.0f, 255.0f)));
		bin.Write(u8(0x04));
		bin.WriteFixedLengthString(pane.Name, 24);
		bin.Write(u32(0));
		bin.Write(u32(0));
		for (float value : { pane.X, pane.Y, 0.0f, 0.0f, 0.0f, pane.Turn, pane.Wide, pane.High, pane.Width, pane.Height })
			bin.Write(value);
		return bin;
	}

	void Patch(Buffer& bin, size_t at, size_t value)
	{
		const auto end = bin.Position;
		bin.Position = at;
		bin.Write(u32(value));
		bin.Position = end;
	}

	std::vector<u8> Keys(const PaiTagEntry& curve)
	{
		Buffer keys;
		keys.ByteOrder = Endianness::LittleEndian;
		for (const auto& key : curve.KeyFrames)
		{
			keys.Write(key.Frame);
			if (curve.DataType == 2)
			{
				keys.Write(key.Value);
				keys.Write(key.Blend);
			}
			else
			{
				keys.Write(u16(key.Value));
				keys.Write(u16(key.Blend));
			}
		}
		return keys.getBuffer();
	}

	// One animation without the keys of its curves. Tells for every curve where it begins.
	std::vector<u8> Frame(Bflan& animation, std::vector<std::pair<std::vector<u8>, size_t>>& curves)
	{
		auto moves = dynamic_cast<Pai1Section*>(animation.Sections.back());
		if (!moves || !moves->Textures.empty())
			throw std::runtime_error("pai1");

		Buffer bin;
		bin.ByteOrder = Endianness::LittleEndian;
		bin.Write(moves->FrameSize);
		bin.Write(moves->Flags);
		bin.Write(u8(0));
		bin.Write(u16(0));
		bin.Write(u16(moves->Entries.size()));
		bin.Write(u32(bin.Position + 4 + 8)); // Counted from the head of the section, 8 bytes further ahead.
		const auto table = bin.Position;
		for (size_t i = 0; i < moves->Entries.size(); i++)
			bin.Write(u32(0));
		for (size_t i = 0; i < moves->Entries.size(); i++)
		{
			const auto& entry = moves->Entries[i];
			if (entry.Target == PaiEntry::AnimationTarget::UserData)
				throw std::runtime_error(entry.Name);
			const auto start = bin.Position;
			Patch(bin, table + i * 4, start + 8);
			bin.WriteFixedLengthString(entry.Name, 28);
			bin.Write(u8(entry.Tags.size()));
			bin.Write(u8(entry.Target));
			bin.Write(u16(0));
			const auto tags = bin.Position;
			for (size_t k = 0; k < entry.Tags.size(); k++)
				bin.Write(u32(0));
			for (size_t k = 0; k < entry.Tags.size(); k++)
			{
				const auto& tag = entry.Tags[k];
				if (tag.TagType == "FLEU")
					throw std::runtime_error(entry.Name);
				Patch(bin, tags + k * 4, bin.Position - start);
				bin.Write(tag.TagType, Buffer::BinaryString::NoPrefixOrTermination);
				bin.Write(u32(tag.Entries.size()));
				for (size_t n = 0; n < tag.Entries.size(); n++)
					bin.Write(u32(8 + tag.Entries.size() * 4 + n * 12));
				for (const auto& curve : tag.Entries)
				{
					curves.push_back({ Keys(curve), bin.Position });
					bin.Write(curve.Index);
					bin.Write(curve.AnimationTarget);
					bin.Write(curve.DataType);
					bin.Write(u16(curve.KeyFrames.size()));
					bin.Write(u16(0));
					bin.Write(u32(0));
				}
			}
		}

		const auto data = bin.getBuffer();
		delete animation.Sections.back();
		animation.Sections.back() = new BflanSection("pai1", data);
		auto file = animation.WriteFile();
		for (auto& [keys, at] : curves)
			at += file.size() - data.size();
		return file;
	}

	u32 Hash(const std::string& name)
	{
		u32 hash = 0;
		for (const char c : name)
			hash = hash * 0x65 + c;
		return hash;
	}

	u32 Read32(const std::vector<u8>& data, size_t at)
	{
		return data.at(at) | data.at(at + 1) << 8 | data.at(at + 2) << 16 | u32(data.at(at + 3)) << 24;
	}

	Panes::PanePtr Carrier(const PaneData& pane)
	{
		Buffer bin = NewPane(pane, 0);
		bin.Position = 0;
		return std::make_shared<Panes::Pan1Pane>(bin, bin.ByteOrder);
	}

	Panes::PanePtr Picture(const PaneData& pane, ImU32 color, u16 material, const std::array<float, 4>& cell)
	{
		Buffer bin = NewPane(pane, 16 + 4 + 32);
		for (int i = 0; i < 4; i++)
			bin.Write(u32(color)); // Red comes first in both.
		bin.Write(material);
		bin.Write(u8(1));
		bin.Write(u8(0));
		const auto [left, top, right, bottom] = cell;
		for (float value : { left, top, right, top, left, bottom, right, bottom })
			bin.Write(value);
		bin.Position = 0;
		return std::make_shared<Panes::Pic1Pane>(bin, bin.ByteOrder);
	}
}

Leben::Leben(std::string_view text)
{
	const auto json = nlohmann::json::parse(text);
	Back = std::stoul(json.at("back").get<std::string>(), nullptr, 16);
	White = json.at("white").get<std::array<float, 4>>();
	Loop = json.at("loop").get<float>();
	Rounds = json.at("rounds").get<int>();

	for (const auto& row : json.at("parts"))
	{
		Part part{};
		part.Parent = row.at("p").get<int>();
		part.Width = row.at("s").at(0).get<float>();
		part.Height = row.at("s").at(1).get<float>();
		part.OriginX = row.at("o").at(0).get<int>();
		part.OriginY = row.at("o").at(1).get<int>();
		part.Color = std::stoul(row.at("c").get<std::string>(), nullptr, 16);
		part.Drawn = row.contains("u");
		if (part.Drawn)
			part.Cell = row.at("u").get<std::array<float, 4>>();
		if (part.Parent >= (int)Parts.size())
			throw std::runtime_error("scene.json");

		for (size_t i = 0; i < Moves; i++)
		{
			const auto& track = row.at("t").at(std::to_string(Targets[i]));
			if (track.is_number())
				part.Tracks[i].push_back({ 0, track.get<float>(), 0 });
			else
				for (const auto& key : track)
					part.Tracks[i].push_back({ key.at(0).get<float>(), key.at(1).get<float>(), key.at(2).get<float>() });
			if (part.Tracks[i].empty())
				throw std::runtime_error("scene.json");
		}
		Parts.push_back(std::move(part));
	}
}

float Leben::At(const std::vector<Key>& track, float frame)
{
	if (track.size() == 1 || frame <= track.front().Frame)
		return track.front().Value;
	auto next = std::upper_bound(track.begin(), track.end(), frame, [](float f, const Key& key) { return f < key.Frame; });
	if (next == track.end())
		return track.back().Value;

	const Key &a = next[-1], &b = *next;
	const float d = b.Frame - a.Frame, p = (frame - a.Frame) / d;
	return a.Value + (a.Value - b.Value) * (2 * p - 3) * p * p + d * (p - 1) * (a.Slope * (p - 1) + b.Slope * p) * p;
}

void Leben::Zeichnen(ImDrawList* draw, ImTextureID sheet, ImVec2 from, ImVec2 to, double seconds) const
{
	struct Place { float A, B, C, D, X, Y; }; // Columns of a 2 x 3 matrix.
	std::vector<Place> places;
	places.reserve(Parts.size());

	const float frame = std::fmod(seconds * 60, (double)Loop), unit = (to.x - from.x) / 1280;
	const ImVec2 middle{ (from.x + to.x) / 2, (from.y + to.y) / 2 };

	draw->PushClipRect(from, to, true);
	draw->AddRectFilled(from, to, Back);
	for (const auto& part : Parts)
	{
		const float angle = At(part.Tracks[Turn], frame) * IM_PI / 180, cos = std::cos(angle), sin = std::sin(angle);
		const float wide = At(part.Tracks[Wide], frame), high = At(part.Tracks[High], frame);
		Place own{ cos * wide, sin * wide, -sin * high, cos * high, At(part.Tracks[X], frame), At(part.Tracks[Y], frame) };
		if (part.Parent >= 0)
		{
			const auto& up = places[part.Parent];
			own = { up.A * own.A + up.C * own.B, up.B * own.A + up.D * own.B, up.A * own.C + up.C * own.D, up.B * own.C + up.D * own.D,
				up.A * own.X + up.C * own.Y + up.X, up.B * own.X + up.D * own.Y + up.Y };
		}
		places.push_back(own);

		const int alpha = std::clamp((int)At(part.Tracks[Alpha], frame), 0, 255);
		if (!part.Drawn || !alpha)
			continue;

		const float left = part.OriginX == 0 ? -part.Width / 2 : part.OriginX == 1 ? 0 : -part.Width;
		const float top = part.OriginY == 0 ? part.Height / 2 : part.OriginY == 1 ? 0 : part.Height;
		auto corner = [&](float x, float y) {
			return ImVec2(middle.x + (own.A * x + own.C * y + own.X) * unit, middle.y - (own.B * x + own.D * y + own.Y) * unit);
		};
		draw->AddImageQuad(sheet, corner(left, top), corner(left + part.Width, top), corner(left + part.Width, top - part.Height), corner(left, top - part.Height),
			{ part.Cell[0], part.Cell[1] }, { part.Cell[2], part.Cell[1] }, { part.Cell[2], part.Cell[3] }, { part.Cell[0], part.Cell[3] },
			(part.Color & 0xFFFFFF) | (ImU32)alpha << 24);
	}
	draw->PopClipRect();
}

void Leben::Einbauen(SARC::SarcData& menu, const std::string& texture) const
{
	if (!menu.files.count(Menu) || !menu.files.count(Wall))
		throw std::runtime_error("ResidentMenu.szs");

	// The background shows the empty color only, everything else is a piece in front of it.
	{
		BflytFile layout(menu.files[Wall]);
		auto wall = std::dynamic_pointer_cast<Panes::Pic1Pane>(layout["exelixBG"]);
		if (!wall || wall->UvCoords.empty())
			throw std::runtime_error(Wall);
		wall->UvCoords[0] = { { White[0], White[1] }, { White[2], White[1] }, { White[0], White[3] }, { White[2], White[3] } };
		const RGBAColor color(Back & 255, Back >> 8 & 255, Back >> 16 & 255, 255);
		wall->ColorTopLeft = wall->ColorTopRight = wall->ColorBottomLeft = wall->ColorBottomRight = color;
		menu.files[Wall] = layout.SaveFile();
	}

	// The animations that show the menu and move its background. After that they go on for minutes.
	std::vector<std::pair<std::string, std::unique_ptr<Bflan>>> animations;
	std::vector<std::string> groups;
	for (const auto& [name, data] : menu.files)
	{
		if (!name.starts_with("anim/RdtBase_") || !name.ends_with(".bflan"))
			continue;
		auto animation = std::make_unique<Bflan>(data);
		auto moves = animation->FindSectionByType<Pai1Section>();
		auto head = animation->FindSectionByType<Pat1Section>();
		if (!moves || !head || moves->Flags || std::ranges::none_of(moves->Entries, [](const auto& entry) { return entry.Name == Behind; }))
			continue;
		groups.insert(groups.end(), head->Groups.begin(), head->Groups.end());
		animations.emplace_back(name, std::move(animation));
	}
	if (animations.empty())
		throw std::runtime_error("RdtBase.bflan");

	BflytFile layout(menu.files[Menu]);
	auto behind = layout[Behind];
	auto parent = behind ? behind->Parent.lock() : nullptr;
	if (!parent)
		throw std::runtime_error(Menu);

	const u16 material = BflytPatcher(layout).AddBgMat(texture);
	auto root = Carrier({ .Name = Root, .Width = 1280, .Height = 720 });
	std::vector<Panes::PanePtr> panes;
	std::vector<std::string> names = { Root };

	for (size_t i = 0; i < Parts.size(); i++)
	{
		const auto& part = Parts[i];
		auto first = [&](Move move) { return part.Tracks[move].front().Value; };
		const PaneData data{ NameOf(i), first(X), first(Y), first(Turn), first(Wide), first(High), part.Width, part.Height, first(Alpha), part.OriginX, part.OriginY };
		panes.push_back(part.Drawn ? Picture(data, part.Color, material, part.Cell) : Carrier(data));
		auto& up = part.Parent < 0 ? root : panes[part.Parent];
		panes.back()->Parent = up;
		up->Children.push_back(panes.back());
		names.push_back(data.Name);
	}
	root->Parent = parent;
	auto& row = parent->Children;
	row.insert(std::find(row.begin(), row.end(), behind) + 1, root);

	for (const auto& group : groups)
	{
		auto pane = layout.FindPane([&](const Panes::PanePtr& p) {
			auto own = std::dynamic_pointer_cast<Panes::Grp1Pane>(p);
			return own && own->GroupName == group;
		});
		auto own = std::dynamic_pointer_cast<Panes::Grp1Pane>(pane);
		if (!own)
			throw std::runtime_error(group);
		if (std::ranges::find(own->Panes, Root) == own->Panes.end())
			own->Panes.insert(own->Panes.end(), names.begin(), names.end());
	}
	menu.files[Menu] = layout.SaveFile();

	for (auto& [name, animation] : animations)
	{
		auto moves = const_cast<Pai1Section*>(animation->FindSectionByType<Pai1Section>());
		moves->FrameSize = Longest;

		// Fades together with Nintendo's background.
		PaiEntry fade;
		fade.Name = Root;
		fade.Target = PaiEntry::AnimationTarget::Pane;
		for (const auto& entry : moves->Entries)
			if (entry.Name == Behind)
				for (const auto& tag : entry.Tags)
					if (tag.TagType == "FLVC")
						fade.Tags.push_back(tag);
		// The menu can not repeat this animation: With the flag for it the console does not start any more.
		// So it holds as many rounds as fit. Where they end early the whole picture breathes slowly.
		PaiTag breath;
		breath.Unknown = 0;
		breath.TagType = "FLPA";
		for (const u8 target : { Targets[Wide], Targets[High] })
		{
			if (Loop * Rounds >= Longest)
				break;
			PaiTagEntry curve;
			curve.Index = 0;
			curve.AnimationTarget = target;
			curve.DataType = 2;
			bool big = false;
			for (float frame = Loop * Rounds; frame <= Longest; frame += 600, big = !big)
			{
				KeyFrame key;
				key.Frame = frame;
				key.Value = big ? 1.06f : 1;
				key.Blend = 0;
				curve.KeyFrames.push_back(key);
			}
			breath.Entries.push_back(std::move(curve));
		}
		if (!breath.Entries.empty())
			fade.Tags.push_back(std::move(breath));
		moves->Entries.push_back(std::move(fade));

		for (size_t i = 0; i < Parts.size(); i++)
		{
			PaiEntry entry;
			entry.Name = NameOf(i);
			entry.Target = PaiEntry::AnimationTarget::Pane;
			for (const char* type : { "FLPA", "FLVC" })
			{
				PaiTag tag;
				tag.Unknown = 0;
				tag.TagType = type;
				for (size_t move = 0; move < Moves; move++)
				{
					const auto& track = Parts[i].Tracks[move];
					if (track.size() < 2 || (Targets[move] == PaneAlpha) != (tag.TagType == "FLVC"))
						continue;

					PaiTagEntry curve;
					curve.Index = 0;
					curve.AnimationTarget = Targets[move];
					curve.DataType = 2;
					// A turn goes on where it ended. Other pieces end where they began or jump back unseen.
					const float step = track.back().Value - track.front().Value;
					const bool turns = move == Turn, jumps = !turns && std::abs(step) > 0.001f;
					for (int round = 0; round < Rounds; round++)
						for (size_t k = round && !jumps ? 1 : 0; k < track.size(); k++)
						{
							KeyFrame key;
							key.Frame = track[k].Frame + round * Loop - (jumps && k + 1 == track.size() ? 0.02f : 0);
							key.Value = track[k].Value + (turns ? round * step : 0);
							key.Blend = track[k].Slope;
							curve.KeyFrames.push_back(key);
						}
					tag.Entries.push_back(std::move(curve));
				}
				if (!tag.Entries.empty())
					entry.Tags.push_back(std::move(tag));
			}
			if (!entry.Tags.empty())
				moves->Entries.push_back(std::move(entry));
		}
		menu.files[name] = animation->WriteFile();
	}
}

SARC::PackedSarc Leben::Packen(SARC::SarcData& menu)
{
	// Every animation of the menu that moves the picture holds the same curves for the pieces. The keys of a
	// curve can be anywhere behind it, so the files follow each other and end together: [first][second]...[keys]
	std::vector<std::string> names;
	for (const auto& [name, data] : menu.files)
	{
		if (!name.starts_with("anim/RdtBase_") || !name.ends_with(".bflan"))
			continue;
		const Bflan animation(data);
		const auto moves = animation.FindSectionByType<Pai1Section>();
		if (moves && std::ranges::any_of(moves->Entries, [](const auto& entry) { return entry.Name == Root; }))
			names.push_back(name);
	}
	if (names.size() < 2 || menu.endianness != Endianness::LittleEndian || menu.HashOnly)
		return SARC::Pack(menu);
	std::ranges::sort(names, {}, Hash); // As in the archive, its first file has to stay at the front.

	Buffer all;
	all.ByteOrder = Endianness::LittleEndian;
	std::vector<size_t> starts, moves; // Where the files and their last sections begin.
	std::map<std::vector<u8>, std::vector<size_t>> users;
	for (const auto& name : names)
	{
		Bflan animation(menu.files[name]);
		std::vector<std::pair<std::vector<u8>, size_t>> curves;
		const auto file = Frame(animation, curves);
		starts.push_back(all.Position);
		moves.push_back(all.Position + file.size() - animation.Sections.back()->Data.size() - 8);
		for (auto& [keys, at] : curves)
			users[std::move(keys)].push_back(all.Position + at);
		all.Write(file);
		while (all.Position % 4)
			all.Write(u8(0));
	}
	for (const auto& [keys, places] : users)
	{
		for (const auto at : places)
			Patch(all, at + 8, all.Position - at);
		all.Write(keys);
	}
	const auto size = all.Position;
	for (size_t i = 0; i < names.size(); i++)
	{
		Patch(all, starts[i] + 12, size - starts[i]);
		Patch(all, moves[i] + 4, size - moves[i]);
	}

	// The archive gets it once, then the entries of the other files point into it.
	menu.files[names[0]] = all.getBuffer();
	for (size_t i = 1; i < names.size(); i++)
		menu.files[names[i]] = { 0, 0, 0, 0 };
	auto packed = SARC::Pack(menu);

	auto node = [&packed, &menu](const std::string& name) {
		for (size_t i = 0, at = 0x20; i < menu.files.size(); i++, at += 16)
			if (Read32(packed.data, at) == Hash(name))
				return at + 8;
		throw std::runtime_error(name);
	};
	const u32 begin = Read32(packed.data, node(names[0]));
	for (size_t i = 1; i < names.size(); i++)
	{
		const auto at = node(names[i]);
		const u32 range[] = { u32(begin + starts[i]), u32(begin + size) };
		for (size_t k = 0; k < 8; k++)
			packed.data[at + k] = u8(range[k / 4] >> k % 4 * 8);
	}
	return packed;
}
