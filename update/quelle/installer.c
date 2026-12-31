// Installs an update that Ultrahand has loaded to the SD card, then opens hekate.
#include "installer.h"

#include <string.h>

#include <input/joycon.h>
#include <input/touch.h>
#include <libs/fatfs/ff.h>
#include <mem/heap.h>
#include <utils/btn.h>
#include <utils/util.h>

#include "oberflaeche.h"
#include "paket.h"
#include "takt.h"

#define UPDATE   "config/vela/update.zip"
#define ASSETS   "config/vela/installer.bin"
#define VERSION  "config/vela/version.ini"
#define NYX      "bootloader/nyx.ini"
#define NYX_OWN  "config/vela/nyx.ini"
#define NEUTRAL  THEMES "original/" ASSETS
#define ENTRY    "Update/Install"

#define COLUMN   650
#define BUTTON_W 284
#define BUTTON_H 76
#define BUTTON_Y 500
#define SECOND_X (COLUMN + BUTTON_W + 20)

enum { PRESS_NONE, PRESS_YES, PRESS_NO };

static u32 _input_ready;

static bool _inside(const touch_event *touch, int x)
{
	return touch->x >= x && touch->x < x + BUTTON_W && touch->y >= BUTTON_Y && touch->y < BUTTON_Y + BUTTON_H;
}

static u32 _pressed(bool second)
{
	static touch_event touch;
	jc_gamepad_rpt_t *pad = joycon_poll();
	u8 buttons = btn_read();

	if ((pad && pad->a) || (buttons & BTN_POWER))
		return PRESS_YES;
	if (second && ((pad && (pad->b || pad->plus)) || (buttons & BTN_VOL_DOWN)))
		return PRESS_NO;
	if (_input_ready)
	{
		touch_poll(&touch);
		if (touch.touch && _inside(&touch, COLUMN))
			return PRESS_YES;
		if (touch.touch && second && _inside(&touch, SECOND_X))
			return PRESS_NO;
	}
	return PRESS_NONE;
}

// A button only counts if it was free before. Without a second button the time limit continues.
static u32 _wait(bool second, u32 limit)
{
	u32 start = get_tmr_ms(), free_since = 0, press;
	while (true)
	{
		takt_hold(true);
		press = _pressed(second);
		takt_hold(false);
		if (press && free_since)
			return press;
		if (press)
			start = get_tmr_ms();
		else if (!free_since)
			free_since = 1;
		if (limit && get_tmr_ms() - start > limit)
			return PRESS_YES;
		takt_wait(10);
	}
}

static void _button(int x, const char *key, const char *label, bool main)
{
	u32 back = main ? COLOR_ACCENT : COLOR_BACK, ink = main ? COLOR_ON_ACCENT : COLOR_TEXT;
	ui_sprite(x, BUTTON_Y, main ? SPRITE_BUTTON : SPRITE_FRAME, main ? COLOR_ACCENT : COLOR_SOFT, COLOR_BACK);
	ui_sprite(x + 20, BUTTON_Y + 20, SPRITE_DISC, ink, back);
	ui_text(x + 38, BUTTON_Y + 47, FONT_SMALL, back, ink, ALIGN_CENTER, key);
	ui_text(x + 72, BUTTON_Y + 48, FONT_TEXT, ink, back, ALIGN_LEFT, label);
}

static void _screen(const char *title, u32 logo)
{
	ui_clear();
	ui_logo(logo);
	ui_text(COLUMN, 210, FONT_TITLE, COLOR_TEXT, COLOR_BACK, ALIGN_LEFT, title);
	takt_start();
}

static void _line(u32 number, const char *text)
{
	ui_text(COLUMN, 300 + 44 * number, FONT_TEXT, COLOR_SOFT, COLOR_BACK, ALIGN_LEFT, text);
}

static const char *_part_name(const char *path)
{
	static const struct { const char *start, *name; } parts[] = {
		{ "atmosphere/contents", "Systemmodule" },
		{ "atmosphere",          "Atmosphère" },
		{ "bootloader",          "hekate" },
		{ "config/vela/cheats",  "Cheats" },
		{ "config",              "Einstellungen" },
		{ "switch/.overlays",    "Overlays" },
		{ "switch/.packages",    "Pakete" },
		{ "switch",              "Apps" },
	};
	for (u32 i = 0; i < ARRAY_SIZE(parts); i++)
		if (!strncmp(path, parts[i].start, strlen(parts[i].start)))
			return parts[i].name;
	return "Startdateien";
}

static void _number(u32 value, char *text)
{
	char digits[12];
	u32 count = 0;
	do
		digits[count++] = '0' + value % 10;
	while (value /= 10);
	while (count)
		*text++ = digits[--count];
	*text = 0;
}

static void _progress(u32 percent, const char *path)
{
	static const char *shown;
	char text[8];

	ui_logo(percent);
	ui_box(COLUMN, 230, 500, 150, COLOR_BACK);
	_number(percent, text);
	ui_text(COLUMN - 4, 360, FONT_NUMBER, COLOR_ACCENT, COLOR_BACK, ALIGN_LEFT, text);
	ui_text(COLUMN + 12 + ui_text_width(FONT_NUMBER, text), 360, FONT_TITLE, COLOR_SOFT, COLOR_BACK, ALIGN_LEFT, "%");
	ui_box(COLUMN, 400, 500, 4, COLOR_TRACK);
	ui_box(COLUMN, 400, percent * 5, 4, COLOR_ACCENT);

	const char *part = percent < 100 ? _part_name(path) : "Wird abgeschlossen";
	if (part != shown || !percent)
	{
		ui_box(COLUMN, 420, 500, 50, COLOR_BACK);
		ui_text(COLUMN, 456, FONT_TEXT, COLOR_SOFT, COLOR_BACK, ALIGN_LEFT, part);
		shown = part;
	}
}

static void _read_version(const char *text, char *version)
{
	if (!ini_get(text, "vela", "version", version, 32))
		strcpy(version, "unbekannt");
}

// Undoes what Ultrahand has set up to lead here.
static void _clean_up()
{
	u32 size;
	u8 *nyx = file_load(NYX_OWN, &size);
	if (nyx && file_store(NYX, nyx, size))
		f_unlink(NYX_OWN);
	free(nyx);

	f_unlink(UPDATE);
	f_unlink("atmosphere/package3.ultra");
	f_unlink("atmosphere/stratosphere.romfs.ultra");
}

static u8 *_load_assets(const package_t *package, bool has_package, u32 *size)
{
	char path[330];
	entry_t entry;
	if (theme_folder("theme", THEMES, path))
	{
		// The new version of the theme fits to this program, the one on the card may be older.
		strcat(path, "/" ASSETS);
		u8 *own = NULL;
		if (has_package && package_find(package, path, &entry))
			own = package_extract(&entry, malloc(entry.size), *size = entry.size);
		if (!own)
			own = file_load(path, size);
		if (own)
			return own;
	}
	if (has_package && package_find(package, ASSETS, &entry))
	{
		*size = entry.size;
		return package_extract(&entry, malloc(entry.size), entry.size);
	}
	return file_load(ASSETS, size);
}

// Ultrahand has already asked, so this starts right away.
static void _switch(bool stock, void (*show)())
{
	char failed[256];
	_clean_up();
	menu_remove(ENTRY);
	_screen("", 0);
	show();
	do
	{
		_screen(stock ? "Zu Stock" : "Zu Vela", 0);
		ui_text(COLUMN, 540, FONT_SMALL, COLOR_SOFT, COLOR_BACK, ALIGN_LEFT, "Bitte nicht ausschalten.");
		if (mode_switch(stock, _progress, failed))
		{
			_screen("Fertig", 100);
			_line(0, stock ? "Ab jetzt ist alles Stock." : "Vela ist wieder wie vorher.");
			_line(1, "Es geht gleich in hekate weiter.");
			_button(COLUMN, "A", "Zu hekate", true);
			_wait(false, 4000);
			return;
		}
		_screen("Nicht fertig", 100);
		_line(0, "Diese Datei macht Probleme:");
		if (strlen(failed) > 44)
			strcpy(failed + 41, "...");
		ui_text(COLUMN, 340, FONT_SMALL, COLOR_TEXT, COLOR_BACK, ALIGN_LEFT, failed);
		_line(2, "Ist die Karte voll? Später geht es hier weiter.");
		_button(COLUMN, "A", "Noch einmal", true);
		_button(SECOND_X, "B", "Zu hekate", false);
	}
	while (_wait(true, 0) == PRESS_YES);
}

void installer_run(u32 *framebuffer, void (*show)(), void (*hide)())
{
	package_t package;
	u32 size = 0, asset_size = 0;
	bool to_stock = file_exists(TO_STOCK), change = to_stock || file_exists(TO_VELA);
	bool loaded = !change && file_exists(UPDATE);
	u8 *data = loaded ? file_load(UPDATE, &size) : NULL;
	bool valid = data && package_open(&package, data, size);

	u8 *assets = to_stock ? file_load(NEUTRAL, &asset_size) : NULL;
	if (!assets)
		assets = _load_assets(&package, valid, &asset_size);
	if (!ui_init(framebuffer, assets, asset_size))
		return;

	package_work = takt_work;
	jc_init_hw();
	if (change)
	{
		_input_ready = touch_power_on();
		_switch(to_stock, show);
		takt_stop();
		hide();
		return;
	}
	if (!valid)
	{
		_input_ready = touch_power_on();
		_screen(loaded ? "Download defekt" : "Kein Update", 100);
		_line(0, loaded ? "Die Datei kam nicht vollständig an." : "Es liegt kein Update auf der Karte.");
		_line(1, "Bitte in Ultrahand neu laden:");
		_line(2, "Vela-Downloader, Vela Updater, Vela");
		_button(COLUMN, "A", "Zu hekate", true);
		show();
		_clean_up();
		menu_remove(ENTRY);
		_wait(false, 0);
		takt_stop();
		hide();
		return;
	}

	char now[32], next[32], failed[256];
	entry_t entry;
	char *text = (char *)file_load(VERSION, NULL);
	_read_version(text, now);
	free(text);
	next[0] = 0;
	if (package_find(&package, VERSION, &entry) && entry.size < 1024)
	{
		text = calloc(1, entry.size + 1);
		_read_version(package_extract(&entry, (u8 *)text, entry.size) ? text : NULL, next);
		free(text);
	}

	_input_ready = touch_power_on();
	_screen("Update bereit", 100);
	ui_text(COLUMN,       300, FONT_TEXT, COLOR_SOFT,   COLOR_BACK, ALIGN_LEFT, "Installiert");
	ui_text(COLUMN + 200, 300, FONT_TEXT, COLOR_TEXT,   COLOR_BACK, ALIGN_LEFT, now);
	ui_text(COLUMN,       344, FONT_TEXT, COLOR_SOFT,   COLOR_BACK, ALIGN_LEFT, "Neu");
	ui_text(COLUMN + 200, 344, FONT_TEXT, COLOR_ACCENT, COLOR_BACK, ALIGN_LEFT, next);
	ui_text(COLUMN,       410, FONT_SMALL, COLOR_SOFT,  COLOR_BACK, ALIGN_LEFT, "Spiele, Spielstände und deine Einstellungen");
	ui_text(COLUMN,       440, FONT_SMALL, COLOR_SOFT,  COLOR_BACK, ALIGN_LEFT, "bleiben erhalten.");
	_button(COLUMN, "A", "Installieren", true);
	_button(SECOND_X, "B", "Abbrechen", false);
	ui_text(COLUMN, 622, FONT_SMALL, COLOR_SOFT, COLOR_BACK, ALIGN_LEFT, "Ohne Joy-Con: Power installiert, Leiser bricht ab.");
	show();

	while (_wait(true, 0) == PRESS_YES)
	{
		_screen("Installiere", 0);
		ui_text(COLUMN, 540, FONT_SMALL, COLOR_SOFT, COLOR_BACK, ALIGN_LEFT, "Bitte nicht ausschalten.");
		// In Stock only the part of Vela is new that Stock uses too, the rest waits for the way back.
		strcpy(failed, "config/vela/modus");
		install_result_t result = mode_open(&package) && mode_set_aside() ? package_install(&package, _progress, failed) : INSTALL_WRITE;
		if (result == INSTALL_OK)
		{
			restore_settings();
			if (!mode_provide())
			{
				strcpy(failed, "config/vela/stock");
				result = INSTALL_WRITE;
			}
		}
		if (result == INSTALL_OK)
		{
			rename_repair();
			menu_remove(ENTRY);
			_clean_up();
			_screen("Fertig", 100);
			ui_text(COLUMN, 300, FONT_TEXT, COLOR_SOFT, COLOR_BACK, ALIGN_LEFT, "Installiert ist jetzt");
			ui_text(COLUMN + ui_text_width(FONT_TEXT, "Installiert ist jetzt "), 300, FONT_TEXT, COLOR_ACCENT, COLOR_BACK, ALIGN_LEFT, next);
			_line(1, "Es geht gleich in hekate weiter.");
			_button(COLUMN, "A", "Zu hekate", true);
			_wait(false, 6000);
			break;
		}

		_screen("Nicht fertig", 100);
		_line(0, result == INSTALL_WRITE ? "Diese Datei passt nicht auf die Karte:" : "Diese Datei ist beschädigt:");
		if (strlen(failed) > 44)
			strcpy(failed + 41, "...");
		ui_text(COLUMN, 340, FONT_SMALL, COLOR_TEXT, COLOR_BACK, ALIGN_LEFT, failed);
		_line(2, result == INSTALL_WRITE ? "Ist sie voll? Das Update bleibt liegen." : "Das Update bleibt liegen.");
		_button(COLUMN, "A", "Noch einmal", true);
		_button(SECOND_X, "B", "Zu hekate", false);
	}
	takt_stop();
	hide();
}

void installer_stop()
{
	jc_deinit();
	if (_input_ready)
		touch_power_off();
}
