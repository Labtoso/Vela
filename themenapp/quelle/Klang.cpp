#include "Klang.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <stdexcept>
#include <vector>

// Formats: https://github.com/Kinnay/Nintendo-File-Formats/wiki, names and layout checked against
// libpulsar (p-sam) and Citric Composer (Gota7).
namespace
{
	using u8 = std::uint8_t;
	using u16 = std::uint16_t;
	using s16 = std::int16_t;
	using u32 = std::uint32_t;
	using u64 = std::uint64_t;

	constexpr u32 ToneRate = 48000, ToneLimit = ToneRate, LongestWave = 3; // samples, samples, seconds
	constexpr u32 None = 0xFFFFFFFF;

	struct Broken : std::runtime_error
	{
		using runtime_error::runtime_error;
	};

	using File = std::unique_ptr<FILE, int (*)(FILE*)>;

	File Open(const std::string& path, const char* mode)
	{
		File file(std::fopen(path.c_str(), mode), &std::fclose);
		if (!file)
			throw Broken("cannot open " + path);
		return file;
	}

	// Reads through a few cached blocks, the tables are scattered over the whole archive.
	class Reader
	{
	public:
		explicit Reader(const std::string& path) : file(Open(path, "rb"))
		{
			std::fseek(file.get(), 0, SEEK_END);
			long end = std::ftell(file.get());
			if (end <= 0 || end > 64 * 1024 * 1024)
				throw Broken("unexpected size");
			Size = end;
		}

		void Read(u64 at, void* out, u32 length)
		{
			if (at + length > Size)
				throw Broken("outside of the file");
			auto* to = static_cast<u8*>(out);
			while (length)
			{
				const auto& block = Load(at / BlockSize);
				u32 inside = at % BlockSize, count = std::min<u32>(length, BlockSize - inside);
				std::memcpy(to, block.data() + inside, count);
				to += count;
				at += count;
				length -= count;
			}
		}

		template <typename T> T Get(u64 at)
		{
			T value;
			Read(at, &value, sizeof(value));
			return value;
		}

		u32 Size = 0;

	private:
		static constexpr u32 BlockSize = 16 * 1024;

		struct Block
		{
			u32 Index = None, Used = 0;
			std::vector<u8> Data;
		};

		const std::vector<u8>& Load(u32 index)
		{
			Block* oldest = &blocks[0];
			for (auto& block : blocks)
			{
				if (block.Index == index)
				{
					block.Used = ++clock;
					return block.Data;
				}
				if (block.Used < oldest->Used)
					oldest = &block;
			}
			oldest->Index = None;
			oldest->Data.assign(BlockSize, 0);
			u32 at = index * BlockSize, count = std::min(BlockSize, Size - at);
			if (std::fseek(file.get(), at, SEEK_SET) || std::fread(oldest->Data.data(), 1, count, file.get()) != count)
				throw Broken("cannot read");
			oldest->Index = index;
			oldest->Used = ++clock;
			return oldest->Data;
		}

		File file;
		std::array<Block, 8> blocks;
		u32 clock = 0;
	};

	struct Ref
	{
		u16 Id;
		u32 Offset;
	};

	Ref GetRef(Reader& in, u64 at)
	{
		return { in.Get<u16>(at), in.Get<u32>(at + 4) };
	}

	// Position of a section like INFO in a file that starts at "base".
	u32 Section(Reader& in, u32 base, const char* magic, u16 id, const char* name)
	{
		char found[4];
		in.Read(base, found, 4);
		if (std::memcmp(found, magic, 4) || in.Get<u16>(base + 4) != 0xFEFF)
			throw Broken(std::string("no ") + magic);
		for (u32 i = 0, count = std::min<u32>(in.Get<u16>(base + 16), 8); i < count; i++)
		{
			auto ref = GetRef(in, base + 20 + i * 12);
			if (ref.Id != id)
				continue;
			in.Read(u64(base) + ref.Offset, found, 4);
			if (std::memcmp(found, name, 4))
				throw Broken(std::string("no ") + name);
			return base + ref.Offset;
		}
		throw Broken(std::string("no ") + name);
	}

	// Position of a table that a section or structure points to.
	u32 Child(Reader& in, u32 list, u32 count, u16 id)
	{
		for (u32 i = 0; i < count; i++)
			if (auto ref = GetRef(in, list + i * 8); ref.Id == id && ref.Offset != None)
				return list + ref.Offset;
		throw Broken("table missing");
	}

	u32 Count(Reader& in, u32 table)
	{
		u32 count = in.Get<u32>(table);
		if (count > 0xFFFF)
			throw Broken("table too long");
		return count;
	}

	// Position of an entry in a table of references, 0 if it is empty.
	u32 Entry(Reader& in, u32 table, u32 index)
	{
		if (index >= Count(in, table))
			throw Broken("no such entry");
		auto ref = GetRef(in, table + 4 + index * 8);
		return ref.Offset == None || ref.Id == 0 ? 0 : table + ref.Offset;
	}

	// Optional values: a bit field, then one word for each set bit.
	u32 Flag(Reader& in, u32 at, u32 bit, u32 otherwise)
	{
		u32 bits = in.Get<u32>(at);
		if (!(bits >> bit & 1))
			return otherwise;
		return in.Get<u32>(at + 4 + 4 * __builtin_popcount(bits & ((1u << bit) - 1)));
	}

	struct WaveId
	{
		u32 Archive, Index;
		auto operator<=>(const WaveId&) const = default;
	};

	class Archive
	{
	public:
		explicit Archive(Reader& in) : in(in)
		{
			strings = Section(in, 0, "FSAR", 0x2000, "STRG") + 8;
			strings = Child(in, strings, 2, 0x2400);
			u32 info = Section(in, 0, "FSAR", 0x2001, "INFO") + 8;
			data = Section(in, 0, "FSAR", 0x2002, "FILE") + 8;
			sounds = Child(in, info, 8, 0x2100);
			banks = Child(in, info, 8, 0x2101);
			archives = Child(in, info, 8, 0x2103);
			groups = Child(in, info, 8, 0x2105);
			files = Child(in, info, 8, 0x2106);
			SoundCount = Count(in, sounds);
		}

		std::string Name(u32 sound)
		{
			u32 at = Entry(in, sounds, sound);
			u32 index = at ? Flag(in, at + 20, 0, None) : None;
			if (index >= Count(in, strings))
				return "";
			u32 text = strings + 4 + index * 12;
			std::string name(std::min<u32>(in.Get<u32>(text + 8), 96), '\0');
			in.Read(u64(strings) + in.Get<u32>(text + 4), name.data(), name.size());
			return name.substr(0, name.find('\0'));
		}

		// A sound that plays an entry of a wave file. Changing the entry makes it play another one.
		struct Player
		{
			u32 File, Place, Entry, Tracks;
		};

		std::optional<Player> WavePlayer(u32 sound)
		{
			u32 at = Entry(in, sounds, sound);
			if (!at)
				return {};
			auto detail = GetRef(in, at + 12);
			if (detail.Id != 0x2202 || detail.Offset == None)
				return {};
			u32 place = at + detail.Offset;
			return Player{ in.Get<u32>(at), place, in.Get<u32>(place), in.Get<u32>(place + 4) };
		}

		std::vector<WaveId> Waves(u32 sound)
		{
			u32 at = Entry(in, sounds, sound);
			if (!at)
				return {};
			auto detail = GetRef(in, at + 12);
			auto places = Places(in.Get<u32>(at));
			if (places.empty())
				return {};
			if (detail.Id == 0x2202)
				return FromWaveSound(places[0], in.Get<u32>(at + detail.Offset));
			if (detail.Id == 0x2203)
				return FromSequence(places[0], at + detail.Offset);
			return {};
		}

		// The same wave can be stored more than once, on its own and in groups.
		std::vector<u32> Find(const WaveId& wave)
		{
			std::vector<u32> found;
			u32 at = Entry(in, archives, wave.Archive);
			if (!at)
				return found;
			for (u32 base : Places(in.Get<u32>(at)))
			{
				u32 table = Section(in, base, "FWAR", 0x6800, "INFO") + 8, content = Section(in, base, "FWAR", 0x6801, "FILE") + 8;
				if (wave.Index >= Count(in, table))
					throw Broken("no such wave");
				auto ref = GetRef(in, table + 4 + wave.Index * 12);
				if (ref.Id == 0x1F00 && ref.Offset != None)
					found.push_back(content + ref.Offset);
			}
			return found;
		}

		u32 SoundCount;

	private:
		// All places where a file of the archive is stored.
		const std::vector<u32>& Places(u32 file)
		{
			if (auto known = places.find(file); known != places.end())
				return known->second;
			auto& out = places[file];
			if (u32 at = Inside(file))
				out.push_back(at);
			for (u32 i = 0, count = Count(in, groups); i < count; i++)
			{
				u32 at = Entry(in, groups, i), group = at ? Inside(in.Get<u32>(at)) : 0;
				if (!group)
					continue;
				u32 table = Section(in, group, "FGRP", 0x7800, "INFO") + 8, content = Section(in, group, "FGRP", 0x7801, "FILE") + 8;
				for (u32 j = 0, entries = Count(in, table); j < entries; j++)
				{
					u32 entry = Entry(in, table, j);
					if (!entry || in.Get<u32>(entry) != file)
						continue;
					if (auto ref = GetRef(in, entry + 4); ref.Id == 0x1F00 && ref.Offset != None)
						out.push_back(content + ref.Offset);
				}
			}
			std::sort(out.begin(), out.end());
			out.erase(std::unique(out.begin(), out.end()), out.end());
			return out;
		}

		u32 Inside(u32 file)
		{
			u32 at = Entry(in, files, file);
			if (!at)
				return 0;
			auto where = GetRef(in, at);
			if (where.Id != 0x220C)
				return 0;
			auto ref = GetRef(in, at + where.Offset);
			return ref.Id == 0xFFFF || ref.Offset == None ? 0 : data + ref.Offset;
		}

		// Wave files name their archive by item id: type in the top byte, 5 is a wave archive.
		WaveId GetWave(u32 list, u32 index)
		{
			if (index >= Count(in, list))
				throw Broken("no such wave id");
			u32 id = in.Get<u32>(list + 4 + index * 8);
			if (id >> 24 != 5)
				throw Broken("not a wave archive");
			return { id & 0xFFFFFF, in.Get<u32>(list + 8 + index * 8) };
		}

		std::vector<WaveId> FromWaveSound(u32 file, u32 index)
		{
			std::vector<WaveId> out;
			u32 info = Section(in, file, "FWSD", 0x6800, "INFO") + 8;
			u32 list = Child(in, info, 2, 0x0100), entry = Entry(in, Child(in, info, 2, 0x0101), index);
			if (!entry)
				return out;
			auto ref = GetRef(in, entry + 16); // after the references to the sound info and the tracks
			if (ref.Id != 0x0101 || ref.Offset == None)
				return out;
			u32 notes = entry + ref.Offset;
			for (u32 i = 0, count = Count(in, notes); i < count; i++)
				if (u32 note = Entry(in, notes, i))
					out.push_back(GetWave(list, in.Get<u32>(note)));
			return out;
		}

		// Plays the sequence's commands just far enough to see which instruments it uses.
		std::vector<WaveId> FromSequence(u32 file, u32 detail)
		{
			auto ref = GetRef(in, detail);
			if (ref.Id != 0x0100 || ref.Offset == None)
				return {};
			u32 list = detail + ref.Offset, start = Flag(in, detail + 12, 0, 0);
			u32 block = Section(in, file, "FSEQ", 0x5000, "DATA"), size = in.Get<u32>(block + 4), code = block + 8;
			if (size < 8 || !Count(in, list))
				return {};
			size -= 8;

			std::set<std::pair<u32, u32>> played; // program and key
			std::set<u32> seen;
			std::vector<std::pair<u32, u32>> open{ { start, 0 } };
			u32 bank = 0;

			auto byte = [&](u32& at) {
				if (at >= size)
					throw Broken("sequence leaves its data");
				return in.Get<u8>(code + at++);
			};
			auto number = [&](u32& at) {
				u32 value = 0;
				for (int i = 0; i < 4; i++)
				{
					u8 part = byte(at);
					value = value << 7 | (part & 0x7F);
					if (!(part & 0x80))
						break;
				}
				return value;
			};
			auto place = [&](u32& at) {
				u32 a = byte(at), b = byte(at);
				return a << 16 | b << 8 | byte(at);
			};

			for (int steps = 0; !open.empty() && steps < 4000;)
			{
				auto [at, program] = open.back();
				open.pop_back();
				for (; steps < 4000 && seen.insert(at).second; steps++)
				{
					u8 command = byte(at);
					if (command < 0x80)
					{
						byte(at);
						number(at);
						played.emplace(program, command);
					}
					else if (command == 0x80)
						number(at);
					else if (command == 0x81)
						program = number(at);
					else if (command == 0x88)
					{
						byte(at);
						open.emplace_back(place(at), program);
					}
					else if (command == 0x89)
						at = place(at);
					else if (command == 0x8A)
						open.emplace_back(place(at), program);
					else if (command == 0xB6)
						bank = byte(at);
					else if (command >= 0xB0 && command < 0xE0)
						byte(at);
					else if (command >= 0xE0 && command < 0xF0)
						byte(at), byte(at);
					else if (command == 0xFE)
						byte(at), byte(at);
					else if (command == 0xFD || command == 0xFF)
						break;
					else
						throw Broken("unknown sequence command");
				}
			}

			u32 id = in.Get<u32>(list + 4 + 4 * std::min(bank, Count(in, list) - 1));
			if (id >> 24 != 3)
				return {};
			u32 at = Entry(in, banks, id & 0xFFFFFF);
			auto stored = at ? Places(in.Get<u32>(at)) : std::vector<u32>{};
			if (stored.empty())
				return {};

			u32 info = Section(in, stored[0], "FBNK", 0x5800, "INFO") + 8;
			u32 waves = Child(in, info, 2, 0x0100), instruments = Child(in, info, 2, 0x0101);
			std::set<WaveId> out;
			for (auto [program, key] : played)
				if (program < Count(in, instruments))
					if (u32 instrument = Entry(in, instruments, program))
						for (u32 region : Regions(instrument, key))
							for (u32 velocity : Regions(region, None))
								out.insert(GetWave(waves, in.Get<u32>(velocity)));
			return { out.begin(), out.end() };
		}

		// Instruments and key regions share a layout: direct, by range or by a list of upper ends.
		std::vector<u32> Regions(u32 at, u32 key)
		{
			auto kind = GetRef(in, at);
			if (kind.Offset == None)
				return {};
			u32 base = at + kind.Offset, first = 0, count = 1, refs = base;
			if (kind.Id == 0x6001)
			{
				u8 from = in.Get<u8>(base), to = in.Get<u8>(base + 1);
				if (to < from || (key != None && (key < from || key > to)))
					return {};
				count = to - from + 1;
				refs = base + 4;
				if (key != None)
					first = key - from, count = 1;
			}
			else if (kind.Id == 0x6002)
			{
				count = in.Get<u32>(base);
				if (count > 128)
					throw Broken("too many regions");
				refs = base + 4 + (count + 3) / 4 * 4;
				if (key != None)
				{
					while (first < count && in.Get<u8>(base + 4 + first) < key)
						first++;
					if (first == count)
						return {};
					count = 1;
				}
			}
			else if (kind.Id != 0x6000)
				throw Broken("unknown region");

			std::vector<u32> out;
			for (u32 i = first; i < first + count; i++)
				if (auto ref = GetRef(in, refs + i * 8); ref.Offset != None && ref.Id)
					out.push_back(base + ref.Offset);
			return out;
		}

		Reader& in;
		u32 strings, data, sounds, banks, archives, groups, files;
		std::map<u32, std::vector<u32>> places;
	};

	// ---- samples ----------------------------------------------------------

	// The loudest 20 ms above about 500 Hz, which is what the console's speakers and ears make of it.
	class Loudness
	{
	public:
		explicit Loudness(u32 rate) : window(std::max<u32>(rate / 50, 1)), keep(std::exp(-2 * 3.14159265f * 500 / rate)) {}

		void Add(float x)
		{
			low = x + (low - x) * keep;
			sum += (x - low) * (x - low);
			if (++filled == window)
				Close();
		}

		float Result()
		{
			if (filled)
				Close();
			return std::sqrt(best / window);
		}

	private:
		void Close()
		{
			best = std::max(best, sum);
			sum = 0;
			filled = 0;
		}

		u32 window, filled = 0;
		float keep, low = 0, sum = 0, best = 0;
	};

	using Coefficients = std::array<s16, 16>;

	s16 Clip(int value)
	{
		return std::clamp(value, -32768, 32767);
	}

	struct Channel
	{
		u32 Data, Adpcm;
	};

	struct Wave
	{
		u8 Format;
		bool Loops;
		u32 Rate, Samples, Bytes;
		std::vector<Channel> Channels;
	};

	Wave GetWave(Reader& in, u32 base)
	{
		u32 info = Section(in, base, "FWAV", 0x7000, "INFO") + 8, data = Section(in, base, "FWAV", 0x7001, "DATA");
		Wave wave{ in.Get<u8>(info), in.Get<u8>(info + 1) != 0, in.Get<u32>(info + 4), in.Get<u32>(info + 12), 0, {} };
		if (wave.Format > 2 || wave.Rate < 4000 || wave.Rate > 96000 || !wave.Samples || wave.Samples > 0x4000000)
			throw Broken("unknown wave");
		u32 rest = wave.Samples % 14;
		wave.Bytes = wave.Format == 0 ? wave.Samples : wave.Format == 1 ? wave.Samples * 2
			: wave.Samples / 14 * 8 + (rest ? 1 + (rest + 1) / 2 : 0);

		u32 table = info + 20, count = Count(in, table);
		if (count < 1 || count > 8)
			throw Broken("unknown channels");
		for (u32 i = 0; i < count; i++)
		{
			u32 at = Entry(in, table, i);
			if (!at)
				throw Broken("no channel");
			auto samples = GetRef(in, at), adpcm = GetRef(in, at + 8);
			if (samples.Id != 0x1F00 || (wave.Format == 2 && adpcm.Id != 0x0300))
				throw Broken("no samples");
			Channel channel{ data + 8 + samples.Offset, wave.Format == 2 ? at + adpcm.Offset : 0 };
			// Must lie inside the wave's own data, so that nothing else can ever be overwritten.
			if (samples.Offset > in.Size || u64(samples.Offset) + wave.Bytes + 8 > in.Get<u32>(data + 4) || u64(data) + 8 + samples.Offset + wave.Bytes > in.Size)
				throw Broken("samples outside of the wave");
			if (channel.Adpcm && (channel.Adpcm < info || channel.Adpcm + 44 > info - 8 + in.Get<u32>(info - 4)))
				throw Broken("coefficients outside of the wave");
			wave.Channels.push_back(channel);
		}
		return wave;
	}

	float Measure(Reader& in, const Wave& wave)
	{
		Loudness out(wave.Rate);
		const auto& channel = wave.Channels[0];
		if (wave.Format < 2)
		{
			for (u32 i = 0; i < wave.Samples; i++)
				out.Add(wave.Format ? in.Get<s16>(channel.Data + i * 2) / 32768.f : in.Get<std::int8_t>(channel.Data + i) / 128.f);
			return out.Result();
		}
		auto table = in.Get<Coefficients>(channel.Adpcm);
		int one = in.Get<s16>(channel.Adpcm + 34), two = in.Get<s16>(channel.Adpcm + 36), header = 0;
		for (u32 i = 0; i < wave.Samples; i++)
		{
			u32 at = channel.Data + i / 14 * 8, inside = i % 14;
			if (!inside)
				header = in.Get<u8>(at);
			u8 pair = in.Get<u8>(at + 1 + inside / 2);
			int nibble = inside & 1 ? pair & 15 : pair >> 4, set = header >> 4 & 7;
			nibble = nibble > 7 ? nibble - 16 : nibble;
			int now = Clip((nibble * (1 << (header & 15)) * 2048 + 1024 + table[set * 2] * one + table[set * 2 + 1] * two) >> 11);
			two = one;
			one = now;
			out.Add(now / 32768.f);
		}
		return out.Result();
	}

	// 16 bit mono WAV with 48 kHz.
	std::vector<float> LoadTone(const std::string& path)
	{
		Reader in(path);
		char magic[4];
		in.Read(0, magic, 4);
		if (std::memcmp(magic, "RIFF", 4))
			throw Broken("no WAV");
		for (u64 at = 12; at + 8 <= in.Size;)
		{
			in.Read(at, magic, 4);
			u32 size = in.Get<u32>(at + 4);
			if (!std::memcmp(magic, "fmt ", 4) && (in.Get<u16>(at + 10) != 1 || in.Get<u32>(at + 12) != ToneRate || in.Get<u16>(at + 22) != 16))
				throw Broken("wrong WAV format");
			if (!std::memcmp(magic, "data", 4))
			{
				std::vector<float> out(std::min(size / 2, ToneLimit));
				for (u32 i = 0; i < out.size(); i++)
					out[i] = in.Get<s16>(at + 8 + i * 2) / 32768.f;
				return out;
			}
			at += 8 + u64(size) + (size & 1);
		}
		throw Broken("empty WAV");
	}

	// Brings the tone to the wave's rate, length and loudness.
	std::vector<s16> Fit(const std::vector<float>& tone, const Wave& wave, float target)
	{
		const double step = double(ToneRate) / wave.Rate, cut = std::min(1.0, 1 / step);
		const u32 length = std::min<u64>(wave.Samples, u64(tone.size() / step));
		const int reach = std::ceil(8 / cut);
		std::vector<float> fitted(length);
		if (step == 1)
			std::copy_n(tone.begin(), length, fitted.begin());
		else
			for (u32 i = 0; i < length; i++)
			{
				const double middle = i * step;
				double sum = 0;
				for (int k = std::max(0, int(middle) - reach + 1); k <= std::min<int>(tone.size() - 1, int(middle) + reach); k++)
				{
					double x = k - middle, a = 3.14159265358979 * x * cut;
					double window = 0.5 + 0.5 * std::cos(3.14159265358979 * x / (reach + 1));
					sum += tone[k] * cut * (std::abs(a) < 1e-9 ? 1 : std::sin(a) / a) * window;
				}
				fitted[i] = sum;
			}

		Loudness loud(wave.Rate);
		float peak = 1e-6f;
		const u32 fade = std::min<u32>(wave.Rate / 100, length);
		for (u32 i = 0; i < length; i++)
		{
			if (length - i < fade)
				fitted[i] *= float(length - i - 1) / fade;
			loud.Add(fitted[i]);
			peak = std::max(peak, std::abs(fitted[i]));
		}
		const float gain = std::min(target / std::max(loud.Result(), 1e-6f), 0.92f / peak);
		std::vector<s16> out(length);
		for (u32 i = 0; i < length; i++)
			out[i] = Clip(std::lround(fitted[i] * gain * 32767));
		return out;
	}

	// Seven predictors for seven stretches of the tone, and none at all for silence.
	Coefficients Predict(const std::vector<s16>& pcm)
	{
		Coefficients out{};
		u32 from = 0;
		for (int set = 1; set < 8; set++)
		{
			u32 to = pcm.size() * set * set / 49;
			double a = 0, b = 0, c = 0, d = 0, e = 0;
			for (u32 i = std::max(from, 2u); i < to; i++)
			{
				double x = pcm[i], one = pcm[i - 1], two = pcm[i - 2];
				a += one * one;
				b += one * two;
				c += two * two;
				d += x * one;
				e += x * two;
			}
			from = to;
			double divisor = a * c - b * b;
			if (a < 1 || divisor < a * c * 1e-9)
				continue;
			double first = (d * c - e * b) / divisor, second = std::clamp((e * a - d * b) / divisor, -0.998, 0.998);
			first = std::clamp(first, -(0.998 - second), 0.998 - second);
			out[set * 2] = std::lround(first * 2048);
			out[set * 2 + 1] = std::lround(second * 2048);
		}
		return out;
	}

	std::vector<u8> Encode(const std::vector<s16>& pcm, const Coefficients& table)
	{
		std::vector<u8> out;
		out.reserve(pcm.size() / 14 * 8 + 8);
		int one = 0, two = 0;
		for (u32 start = 0; start < pcm.size(); start += 14)
		{
			const int count = std::min<u32>(14, pcm.size() - start);
			double least = 1e30;
			std::array<u8, 8> best{};
			int bestOne = 0, bestTwo = 0;
			for (int set = 0; set < 8; set++)
				for (int scale = 0; scale < 12; scale++)
				{
					std::array<u8, 8> frame{};
					frame[0] = set << 4 | scale;
					int a = one, b = two;
					double error = 0;
					for (int i = 0; i < count && error < least; i++)
					{
						const int guess = table[set * 2] * a + table[set * 2 + 1] * b;
						const int unit = 2048 << scale;
						const double wish = (pcm[start + i] * 2048.0 - guess) / unit;
						const int nibble = std::clamp<long>(std::lround(wish), -8, 7);
						const int now = Clip((nibble * unit + 1024 + guess) >> 11);
						error += double(now - pcm[start + i]) * (now - pcm[start + i]);
						frame[1 + i / 2] |= (nibble & 15) << (i & 1 ? 0 : 4);
						b = a;
						a = now;
					}
					if (error < least)
					{
						least = error;
						best = frame;
						bestOne = a;
						bestTwo = b;
					}
				}
			one = bestOne;
			two = bestTwo;
			out.insert(out.end(), best.begin(), best.end());
		}
		return out;
	}

	void Write(FILE* file, u32 at, const void* data, u32 length)
	{
		if (std::fseek(file, at, SEEK_SET) || std::fwrite(data, 1, length, file) != length)
			throw Broken("cannot write");
	}

	void Replace(FILE* file, const Wave& wave, const std::vector<s16>& pcm)
	{
		std::vector<u8> bytes;
		Coefficients table{};
		if (wave.Format == 0)
			for (s16 x : pcm)
				bytes.push_back(x >> 8);
		else if (wave.Format == 1)
			bytes.assign(reinterpret_cast<const u8*>(pcm.data()), reinterpret_cast<const u8*>(pcm.data() + pcm.size()));
		else
			bytes = Encode(pcm, table = Predict(pcm));
		bytes.resize(std::min<u32>(bytes.size(), wave.Bytes));

		const std::vector<u8> silence(4096, 0);
		for (const auto& channel : wave.Channels)
		{
			Write(file, channel.Data, bytes.data(), bytes.size());
			for (u32 done = bytes.size(); done < wave.Bytes;)
			{
				u32 count = std::min<u32>(silence.size(), wave.Bytes - done);
				Write(file, channel.Data + done, silence.data(), count);
				done += count;
			}
			if (wave.Format == 2)
			{
				// Coefficients, then the state at the start: header of the first frame and two past samples.
				Write(file, channel.Adpcm, table.data(), 32);
				const u16 state[3] = { bytes.empty() ? u16(0) : u16(bytes[0]), 0, 0 };
				Write(file, channel.Adpcm + 32, state, 6);
			}
		}
	}

	// ---- which tone belongs to which sound ---------------------------------

	// The first match wins, names are compared in lower case. The log lists all names of a firmware.
	constexpr std::pair<const char*, const char*> Roles[] = {
		// The icons at the bottom: moving onto them, then opening them (from the menu and the lock screen).
		{ "newsbtnfocus", "neuigkeiten_kurz" }, { "albumbtnfocus", "album_kurz" }, { "shopbtnfocus", "shop_kurz" },
		{ "nsobtnfocus", "symbol" }, { "appletbtnfocus", "symbol" }, { "appletgraybtnfocus", "symbol" },
		{ "startupnews", "neuigkeiten" }, { "entnews", "neuigkeiten" }, { "startupshop", "shop" }, { "entshop", "shop" },
		{ "startupalbum", "album" }, { "entalbum", "album" }, { "startupcontroller", "controller" }, { "entcontroller", "controller" },
		{ "startupset", "einstellungen" }, { "entset", "einstellungen" }, { "startupsleep", "standby" },
		{ "startupnso", "online" }, { "entnso", "online" }, { "startupvgc", "karten" }, { "entvgc", "karten" },
		{ "startupsplay", "teilen" }, { "entsplay", "teilen" }, { "startupflc", "software" }, { "entflc", "software" },
		{ "startupmypage", "profil" }, { "entmypage", "profil" },
		// Returning to the menu, from a game as well as from an icon. The software list shares its wave with the games.
		{ "startupmenu", "heim" }, { "gameicondecide", "start" }, { "flcicondecide", "start" },
		// Plays along with other sounds, a tone of its own would double them.
		{ "gameiconeffect", "-" },
		{ "error", "rand" }, { "limit", "rand" }, { "invalid", "rand" },
		{ "unlockkey", "taste" }, { "unlock", "entsperrt" },
		{ "finish", "zurueck" }, { "cancel", "zurueck" }, { "back", "zurueck" }, { "close", "zurueck" }, { "return", "zurueck" },
		{ "unfocus", "tippen" }, { "slider", "tippen" }, { "tick", "tippen" }, { "scroll", "tippen" },
		{ "navifocus", "seite" }, { "tabfocus", "seite" }, { "footerfocus", "seite" }, { "focus", "fokus" }, { "cursor", "fokus" },
		{ "notif", "auf" }, { "popup", "auf" }, { "dialog", "auf" }, { "open", "auf" }, { "appear", "auf" },
		{ "launch", "start" }, { "gamestart", "start" }, { "startup", "start" }, { "boot", "start" },
		{ "decide", "wahl" }, { "touch", "wahl" }, { "select", "wahl" }, { "btn", "wahl" }, { "key", "tippen" },
	};

	std::string Role(std::string name)
	{
		std::transform(name.begin(), name.end(), name.begin(), [](unsigned char c) { return std::tolower(c); });
		for (auto [part, role] : Roles)
			if (name.find(part) != std::string::npos)
				return role;
		return "";
	}

	// These share one wave with all other icons, so each needs a wave of its own. It comes from a sound
	// that can play the same as its twin: the icon opened from the lock screen instead of the menu.
	constexpr const char* OwnWave[] = { "SeNewsBtnFocus", "SeAlbumBtnFocus", "SeShopBtnFocus" };
	constexpr std::pair<const char*, const char*> Twins[] = {
		{ "EntShop", "StartupShop" }, { "EntAlbum", "StartupAlbum" }, { "EntSet", "StartupSet" },
	};

	struct Move
	{
		std::string Name, From;
		WaveId Now, Next;
		std::vector<std::pair<u32, u32>> Changes; // place and new entry
	};

	std::vector<Move> PlanMoves(Reader& in, Archive& archive)
	{
		std::map<std::string, u32> numbers;
		std::map<u32, WaveId> single;
		std::map<WaveId, u32> users;
		for (u32 i = 0; i < archive.SoundCount; i++)
			try
			{
				numbers.emplace(archive.Name(i), i);
				auto waves = archive.Waves(i);
				for (const auto& id : std::set<WaveId>(waves.begin(), waves.end()))
					users[id]++;
				if (waves.size() == 1)
					single.emplace(i, waves[0]);
			}
			catch (const Broken&)
			{
				return {}; // A sound that can't be read might use any of the waves.
			}

		auto find = [&](const char* name) -> std::optional<u32> {
			auto at = numbers.find(name);
			return at != numbers.end() && single.count(at->second) ? std::optional(at->second) : std::nullopt;
		};
		auto fits = [&](const WaveId& id) {
			auto places = archive.Find(id);
			for (u32 at : places)
			{
				const Wave wave = GetWave(in, at);
				const u32 ms = u64(wave.Samples) * 1000 / wave.Rate;
				if (wave.Loops || ms < 40 || ms > LongestWave * 1000)
					return false;
			}
			return !places.empty();
		};

		std::vector<Move> moves;
		size_t next = 0;
		for (const char* name : OwnWave)
		{
			auto sound = find(name);
			if (!sound || users[single.at(*sound)] < 2)
				continue;
			auto player = archive.WavePlayer(*sound);
			for (; player && next < std::size(Twins); next++)
			{
				auto from = find(Twins[next].first), twin = find(Twins[next].second);
				if (!from || !twin)
					continue;
				auto free = archive.WavePlayer(*from), other = archive.WavePlayer(*twin);
				const WaveId id = single.at(*from);
				if (!free || !other || users[id] != 1 || !(id != single.at(*twin)) || free->File != player->File || other->File != player->File
					|| free->Tracks != player->Tracks || other->Tracks != player->Tracks || !fits(id) || !fits(single.at(*twin)))
					continue;
				moves.push_back({ name, Twins[next].first, single.at(*sound), id, { { player->Place, free->Entry }, { free->Place, other->Entry } } });
				next++;
				break;
			}
		}
		return moves;
	}

	void Copy(const std::string& from, const std::string& to)
	{
		auto in = Open(from, "rb"), out = Open(to, "wb");
		std::vector<u8> part(64 * 1024);
		while (auto count = std::fread(part.data(), 1, part.size(), in.get()))
			if (std::fwrite(part.data(), 1, count, out.get()) != count)
				throw Broken("cannot write");
		if (std::ferror(in.get()) || std::fflush(out.get()))
			throw Broken("cannot copy");
	}
}

bool KlangEinbauen(const std::string& source, const std::string& sounds, const std::string& target, const std::string& log)
{
	const std::string draft = target + ".neu";
	try
	{
		Reader in(source);
		Archive archive(in);
		Copy(source, draft);
		File out = Open(draft, "r+b");
		File notes(log.empty() ? nullptr : std::fopen(log.c_str(), "w"), &std::fclose);
		auto note = [&](const std::string& name, const std::string& text) {
			if (notes)
				std::fprintf(notes.get(), "%s: %s\n", name.c_str(), text.c_str());
		};

		// Several names can share a wave. Those with a role go first, they know what the wave is for.
		std::set<WaveId> done;
		std::set<u32> written;
		u32 replaced = 0;
		std::set<std::string> moved;
		std::vector<Move> moves;
		try
		{
			moves = PlanMoves(in, archive);
		}
		catch (const Broken&)
		{
			// All icons share one tone then.
		}
		for (const auto& move : moves)
		{
			std::vector<float> tone;
			try
			{
				tone = LoadTone(sounds + "/" + Role(move.Name) + ".wav");
			}
			catch (const Broken&)
			{
				continue; // a theme from before these tones existed
			}
			const auto before = archive.Find(move.Now);
			const float loud = before.empty() ? 0 : Measure(in, GetWave(in, before[0]));
			if (loud < 0.0005f)
				continue;
			for (u32 at : archive.Find(move.Next))
			{
				const Wave wave = GetWave(in, at);
				Replace(out.get(), wave, Fit(tone, wave, loud));
				written.insert(at);
			}
			for (auto [place, entry] : move.Changes)
				Write(out.get(), place, &entry, 4);
			done.insert(move.Next);
			moved.insert(move.Name);
			moved.insert(move.From);
			replaced++;
			note(move.Name, "own wave from " + move.From + ", " + Role(move.Name));
		}
		for (int round = 0; round < 3; round++)
			for (u32 i = 0; i < archive.SoundCount; i++)
			{
				std::string name = "?";
				try
				{
					name = archive.Name(i);
					std::string role = Role(name);
					// Icons that still share their wave leave it to the tone for all icons.
					if (role == "-")
					{
						note(name, "kept");
						continue;
					}
					const int turn = role.empty() ? 2 : role.ends_with("_kurz") ? 1 : 0;
					if (turn != round || moved.count(name))
						continue;
					auto waves = archive.Waves(i);
					if (waves.empty())
						note(name, "no waves");
					for (const auto& id : waves)
					{
						const std::string where = std::to_string(id.Archive) + "/" + std::to_string(id.Index);
						if (!done.insert(id).second)
						{
							note(name, where + " already done");
							continue;
						}
						for (u32 at : archive.Find(id))
						{
							if (!written.insert(at).second)
								continue;
							const Wave wave = GetWave(in, at);
							const u32 ms = u64(wave.Samples) * 1000 / wave.Rate;
							const std::string shape = where + ", " + std::to_string(ms) + " ms";
							std::string tone = role;
							if (tone.empty() && ms <= 600)
								tone = ms <= 150 ? "fokus" : "wahl";
							if (tone.empty() || wave.Loops || ms > LongestWave * 1000)
							{
								note(name, shape + ", kept");
								continue;
							}
							const float loud = Measure(in, wave);
							if (loud < 0.0005f)
							{
								note(name, shape + ", silent");
								continue;
							}
							Replace(out.get(), wave, Fit(LoadTone(sounds + "/" + tone + ".wav"), wave, loud));
							replaced++;
							note(name, shape + ", " + tone);
						}
					}
				}
				catch (const Broken& error)
				{
					// Failed writes must not leave half a wave behind.
					if (std::ferror(out.get()) || !std::strcmp(error.what(), "cannot write"))
						throw;
					note(name, error.what());
				}
			}

		if (std::fflush(out.get()) || !replaced)
			throw Broken("nothing replaced");
		out.reset();
		std::remove(target.c_str());
		if (std::rename(draft.c_str(), target.c_str()))
			throw Broken("cannot rename");
		return true;
	}
	catch (const std::exception&)
	{
		std::remove(draft.c_str());
		return false;
	}
}
