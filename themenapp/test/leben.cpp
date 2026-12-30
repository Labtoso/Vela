// Baut die Szenen aus leben.py in ein nachgestelltes HOME-Menü ein und liest das Ergebnis zurück.
// Aufruf: leben <Ordner mit den Dateien der App>
#include <cmath>
#include <iostream>
#include <map>
#include <set>

#include "../quelle/Leben.hpp"
#include "SwitchThemesCommon/Layouts/Bflan.hpp"
#include "SwitchThemesCommon/Layouts/Bflyt/Bflyt.hpp"
#include "SwitchThemesCommon/Layouts/Bflyt/Grp1Pane.hpp"
#include "SwitchThemesCommon/Layouts/Bflyt/Pic1Pane.hpp"
#include "SwitchThemesCommon/NXTheme.hpp"
#include "fs.hpp"

using Section = std::pair<std::string, std::vector<u8>>;

static std::vector<u8> Pane(const std::string& name, bool picture)
{
	Buffer b;
	b.ByteOrder = Endianness::LittleEndian;
	for (u8 v : { 1, 0, 255, 4 })
		b.Write(v);
	b.WriteFixedLengthString(name, 24);
	for (int i = 0; i < 2 + 6; i++)
		b.Write(u32(0));
	for (float v : { 1.0f, 1.0f, 1280.0f, 720.0f })
		b.Write(v);
	if (picture)
	{
		for (int i = 0; i < 4; i++)
			b.Write(0xFFFFFFFFu);
		b.Write(u16(0));
		b.Write(u16(1));
		for (float v : { 0, 0, 1, 0, 0, 1, 1, 1 })
			b.Write(v);
	}
	return b.getBuffer();
}

static std::vector<u8> Group(const std::string& name, const std::vector<std::string>& panes)
{
	Buffer b;
	b.ByteOrder = Endianness::LittleEndian;
	b.WriteFixedLengthString(name, 34);
	b.Write(u16(panes.size()));
	for (auto& p : panes)
		b.WriteFixedLengthString(p, 24);
	return b.getBuffer();
}

static std::vector<u8> Layout(const std::vector<Section>& sections)
{
	Buffer b;
	b.ByteOrder = Endianness::LittleEndian;
	b.Write("FLYT");
	b.Write(u16(0xFEFF));
	b.Write(u16(0x14));
	b.Write(u32(0x09000000));
	b.Write(u32(0));
	b.Write(u16(sections.size()));
	b.Write(u16(0));
	for (auto& [name, data] : sections)
	{
		b.WriteFixedLengthString(name, 4);
		b.Write(u32(data.size() + 8));
		b.Write(data);
	}
	return b.getBuffer();
}

static void Check(bool good, const std::string& what)
{
	if (!good)
		throw std::runtime_error(what);
}

int main(int count, char** args)
{
	const std::vector<u8> none(8), empty;
	for (std::string name : { "vela", "pulsar", "fjell", "iris", "mosaik" })
	{
		auto theme = NxTheme::TryLoad(fs::OpenFile(std::string(args[1]) + "/" + name + "_home_hekate.nxtheme"));
		Check(theme.IsValid() && theme.files.count("scene.json"), "Theme");
		const auto& scene = theme.files.at("scene.json");

		SARC::SarcData menu;
		menu.files["blyt/BgNml.bflyt"] = Layout({ { "lyt1", none }, { "pan1", Pane("RootPane", false) }, { "pas1", empty }, { "pic1", Pane("exelixBG", true) }, { "pae1", empty } });
		menu.files["blyt/RdtBase.bflyt"] = Layout({ { "lyt1", none }, { "pan1", Pane("RootPane", false) }, { "pas1", empty },
			{ "pan1", Pane("L_BgNml", false) }, { "pan1", Pane("N_Root", false) }, { "pae1", empty },
			{ "grp1", Group("RootGroup", {}) }, { "grs1", empty }, { "grp1", Group("Bounce_Root", { "N_Root", "L_BgNml" }) }, { "grp1", Group("G_Root", { "N_Root", "L_BgNml" }) }, { "gre1", empty } });

		auto layout = Patches::LoadLayout(theme.GetMainLayout());
		for (auto& anim : layout.Anims)
		{
			auto own = BflanDeserializer::FromJson(anim.AnimJson);
			own->byteOrder = Endianness::LittleEndian;
			menu.files[anim.FileName] = own->WriteFile();
		}
		const auto before = menu.files;
		Leben(std::string_view((const char*)scene.data(), scene.size())).Einbauen(menu, "White1x1A128^s");

		BflytFile base(menu.files["blyt/RdtBase.bflyt"]);
		auto root = base.GetRootElement();
		Check(root->Children.size() == 3 && root->Children[1]->PaneName == "Vela_Leben" && root->Children[2]->PaneName == "N_Root", "Reihenfolge");
		Check(base.GetMatSection()->Materials.size() == 1, "Material");
		std::set<std::string> panes;
		for (auto it = base.PanesBegin(); it != base.PanesEnd(); ++it)
			if ((*it)->PaneName != "")
				Check(panes.insert((*it)->PaneName).second, "Name doppelt");

		size_t files = 0, bytes = 0, keys = 0;
		float minutes = 0;
		for (auto& [path, data] : menu.files)
		{
			if (data == before.at(path) || !path.ends_with(".bflan"))
				continue;
			Bflan anim(data);
			auto moves = anim.FindSectionByType<Pai1Section>();
			auto head = anim.FindSectionByType<Pat1Section>();
			Check(data == anim.WriteFile(), "bflan");
			auto group = base.FindPane([&](const Panes::PanePtr& p) {
				auto own = std::dynamic_pointer_cast<Panes::Grp1Pane>(p);
				return own && own->GroupName == head->Groups[0];
			});
			auto members = std::dynamic_pointer_cast<Panes::Grp1Pane>(group)->Panes;
			std::set<std::string> known(members.begin(), members.end());
			for (auto& entry : moves->Entries)
			{
				if (!entry.Name.starts_with("Vela_"))
					continue;
				Check(panes.count(entry.Name) && known.count(entry.Name), "Fläche " + entry.Name);
				for (auto& tag : entry.Tags)
					for (auto& curve : tag.Entries)
						for (size_t i = 0; i < curve.KeyFrames.size(); i++, keys++)
						{
							Check(std::isfinite(curve.KeyFrames[i].Value) && std::isfinite(curve.KeyFrames[i].Blend), "Wert");
							Check(!i || curve.KeyFrames[i].Frame > curve.KeyFrames[i - 1].Frame, "Zeit " + entry.Name);
							Check(curve.KeyFrames[i].Frame <= moves->FrameSize, "Ende " + entry.Name);
						}
			}
			files++;
			bytes += data.size();
			minutes = moves->FrameSize / 3600.0f;
		}
		Check(files == 5, "Animationen: " + std::to_string(files));
		std::cout << name << ": " << panes.size() - 4 << " Flächen, " << files << " Animationen, " << bytes / 1024 << " KB, " << minutes << " Minuten\n";
	}
}
