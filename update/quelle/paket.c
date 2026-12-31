// Reads the update package and copies its files to the SD card.
#include "paket.h"

#include <string.h>

#include <libs/fatfs/ff.h>
#include <mem/heap.h>

#include "miniz.h"

#define END_SIGNATURE   0x06054B50
#define ENTRY_SIGNATURE 0x02014B50
#define LOCAL_SIGNATURE 0x04034B50
#define LAST_FILE "bootloader/hekate_ipl.ini"
#define MENU_FOLDER "bootloader/ini/"
#define OWN_ENTRIES "config/vela/eigene_eintraege" // Boot entries were changed by the user.

#define PIECE 0x20000

void (*package_work)() = NULL;

static u32 _crc_table[4][256];

static void _pause()
{
	if (package_work)
		package_work();
}

static u32 _u16(const u8 *p) { return p[0] | p[1] << 8; }
static u32 _u32(const u8 *p) { return _u16(p) | _u16(p + 2) << 16; }

static u32 _crc_add(u32 crc, const u8 *data, u32 size)
{
	if (!_crc_table[0][1])
	{
		for (u32 i = 0; i < 256; i++)
		{
			u32 value = i;
			for (u32 bit = 0; bit < 8; bit++)
				value = value >> 1 ^ (value & 1 ? 0xEDB88320 : 0);
			_crc_table[0][i] = value;
		}
		for (u32 t = 1; t < 4; t++)
			for (u32 i = 0; i < 256; i++)
				_crc_table[t][i] = _crc_table[t - 1][i] >> 8 ^ _crc_table[0][_crc_table[t - 1][i] & 0xFF];
	}

	for (; size && ((size_t)data & 3); size--)
		crc = crc >> 8 ^ _crc_table[0][(crc ^ *data++) & 0xFF];
	for (; size >= 4; size -= 4, data += 4)
	{
		crc ^= *(const u32 *)data;
		crc = _crc_table[3][crc & 0xFF] ^ _crc_table[2][crc >> 8 & 0xFF] ^ _crc_table[1][crc >> 16 & 0xFF] ^ _crc_table[0][crc >> 24];
	}
	while (size--)
		crc = crc >> 8 ^ _crc_table[0][(crc ^ *data++) & 0xFF];
	return crc;
}

static u32 _crc(const u8 *data, u32 size)
{
	return ~_crc_add(~0u, data, size);
}

static bool _parse_hex(const char *text, u32 *value)
{
	*value = 0;
	for (u32 i = 0; i < 8; i++)
	{
		char c = text[i];
		if (c >= '0' && c <= '9')
			c -= '0';
		else if (c >= 'a' && c <= 'f')
			c -= 'a' - 10;
		else
			return false;
		*value = *value << 4 | c;
	}
	return true;
}

// Steps to the next entry of the directory. Returns NULL if anything points outside of the package.
static const u8 *_next(const package_t *package, const u8 *at, entry_t *entry)
{
	const u8 *end = package->data + package->size;
	if (end - at < 46 || _u32(at) != ENTRY_SIGNATURE)
		return NULL;

	u32 name_size = _u16(at + 28), skip = 46 + name_size + _u16(at + 30) + _u16(at + 32), local = _u32(at + 42);
	if ((u32)(end - at) < skip || !name_size || name_size >= sizeof(entry->name) || local > package->size - 30)
		return NULL;

	memcpy(entry->name, at + 46, name_size);
	entry->name[name_size] = 0;
	entry->method = _u16(at + 10);
	entry->crc    = _u32(at + 16);
	entry->packed = _u32(at + 20);
	entry->size   = _u32(at + 24);

	const u8 *header = package->data + local;
	if (_u32(header) != LOCAL_SIGNATURE)
		return NULL;
	u32 start = local + 30 + _u16(header + 26) + _u16(header + 28);
	if (start > package->size || entry->packed > package->size - start)
		return NULL;
	entry->data = package->data + start;

	// Names are plain relative paths.
	if (entry->name[0] == '/' || strstr(entry->name, "..") || strchr(entry->name, ':') || strchr(entry->name, '\\'))
		return NULL;
	return at + skip;
}

// The build writes the checksum of everything in front of the end record into the comment.
bool package_open(package_t *package, const u8 *data, u32 size)
{
	static const char tag[] = "vela:";
	const u32 comment = sizeof(tag) - 1 + 8;
	u32 expected;

	if (size < 22 + comment)
		return false;
	const u8 *end = data + size - 22 - comment;
	if (_u32(end) != END_SIGNATURE || _u16(end + 20) != comment || memcmp(end + 22, tag, sizeof(tag) - 1)
		|| !_parse_hex((const char *)end + 22 + sizeof(tag) - 1, &expected))
		return false;

	package->data = data;
	package->size = end - data;
	package->count = _u16(end + 10);
	package->total = 0;
	if (_u32(end + 16) > package->size || _crc(data, package->size) != expected)
		return false;
	package->directory = data + _u32(end + 16);

	entry_t entry;
	const u8 *at = package->directory;
	for (u32 i = 0; i < package->count; i++)
	{
		if (!(at = _next(package, at, &entry)))
			return false;
		package->total += entry.size;
	}
	return package->count && package->total;
}

bool package_find(const package_t *package, const char *name, entry_t *entry)
{
	const u8 *at = package->directory;
	for (u32 i = 0; i < package->count && at; i++)
	{
		at = _next(package, at, entry);
		if (at && !strcmp(entry->name, name))
			return true;
	}
	return false;
}

static bool _unpack(const entry_t *entry, u8 *buffer)
{
	static tinfl_decompressor state;
	u32 used = 0, done = 0;
	tinfl_status status;

	tinfl_init(&state);
	do
	{
		size_t in = MIN(entry->packed - used, PIECE), out = entry->size - done;
		u32 more = used + in < entry->packed ? TINFL_FLAG_HAS_MORE_INPUT : 0;
		status = tinfl_decompress(&state, entry->data + used, &in, buffer, buffer + done, &out,
			TINFL_FLAG_USING_NON_WRAPPING_OUTPUT_BUF | more);
		used += in;
		done += out;
		_pause();
	}
	while (status == TINFL_STATUS_NEEDS_MORE_INPUT && used < entry->packed);

	return status == TINFL_STATUS_DONE && done == entry->size;
}

// Returns the unpacked file, in the buffer or straight in the package if it is stored. NULL if damaged.
u8 *package_extract(const entry_t *entry, u8 *buffer, u32 capacity)
{
	const u8 *result = buffer;
	if (entry->size > capacity)
		return NULL;
	if (entry->method == 0 && entry->packed == entry->size)
	{
		memcpy(buffer, entry->data, entry->size);
	}
	else if (entry->method != 8 || !_unpack(entry, buffer))
		return NULL;
	return _crc(result, entry->size) == entry->crc ? buffer : NULL;
}

bool file_exists(const char *path)
{
	return f_stat(path, NULL) == FR_OK;
}

u8 *file_load(const char *path, u32 *size)
{
	FIL file;
	if (f_open(&file, path, FA_READ) != FR_OK)
		return NULL;

	UINT got = 0;
	u32 length = f_size(&file);
	u8 *data = malloc(length + 1);
	bool ok = f_read(&file, data, length, &got) == FR_OK && got == length;
	f_close(&file);
	if (!ok)
	{
		free(data);
		return NULL;
	}
	data[length] = 0;
	if (size)
		*size = length;
	return data;
}

static void _remove(const char *path)
{
	f_chmod(path, 0, AM_RDO);
	f_unlink(path);
}

// Writes next to the old file first, so a full card or a power loss never leaves half a file behind.
bool file_store(const char *path, const void *data, u32 size)
{
	char part[270];
	strcpy(part, path);
	strcat(part, ".neu");

	FIL file;
	UINT written = 0;
	if (f_open(&file, part, FA_WRITE | FA_CREATE_ALWAYS) != FR_OK)
		return false;
	bool ok = true;
	for (u32 done = 0; ok && done < size; done += written)
	{
		u32 piece = MIN(size - done, PIECE);
		ok = f_write(&file, (const u8 *)data + done, piece, &written) == FR_OK && written == piece;
		_pause();
	}
	ok = f_close(&file) == FR_OK && ok;
	if (!ok)
	{
		f_unlink(part);
		return false;
	}
	_remove(path);
	return f_rename(part, path) == FR_OK;
}

static bool _same_file(const entry_t *entry, u8 *buffer)
{
	FIL file;
	UINT got = 0;
	if (f_open(&file, entry->name, FA_READ) != FR_OK)
		return false;
	bool same = f_size(&file) == entry->size;
	for (u32 done = 0; same && done < entry->size; done += got)
	{
		u32 piece = MIN(entry->size - done, PIECE);
		same = f_read(&file, buffer + done, piece, &got) == FR_OK && got == piece;
		_pause();
	}
	same = same && _crc(buffer, entry->size) == entry->crc;
	f_close(&file);
	return same;
}

static bool _file_crc(const char *path, u32 *size, u32 *crc)
{
	FIL file;
	UINT got = 0;
	if (f_open(&file, path, FA_READ) != FR_OK)
		return false;
	u8 *buffer = malloc(PIECE);
	bool ok = true;
	*size = f_size(&file);
	*crc = ~0u;
	for (u32 done = 0; ok && done < *size; done += got)
	{
		u32 piece = MIN(*size - done, PIECE);
		ok = f_read(&file, buffer, piece, &got) == FR_OK && got == piece;
		if (ok)
			*crc = _crc_add(*crc, buffer, piece);
		_pause();
	}
	*crc = ~*crc;
	free(buffer);
	f_close(&file);
	return ok;
}

// Files of hekate's look that the user has replaced or taken away. They stay that way.
static char _own_look[64][64];
static u32 _own_count;

static bool _is_own(const char *path)
{
	for (u32 i = 0; i < _own_count; i++)
		if (!strcmp(_own_look[i], path))
			return true;
	return false;
}

// The themes on the card that hekate's look can come from, the one that counts first.
static u32 _look_sources(char sources[3][270])
{
	u32 count = 0;
	if (theme_folder("hekate", HEKATE_THEMES, sources[count]))
		count++;
	if (theme_folder("hekate", THEMES, sources[count]))
		count++;
	if (theme_folder("theme", THEMES, sources[count]))
		count++;
	return count;
}

// A file belongs to the user if it is neither the one of a selected theme nor the one of this package.
// The latter is there if an earlier try was interrupted, and so is the file that was about to replace it.
static void _check_look(const package_t *package, const char *path, char sources[3][270], u32 count, bool any)
{
	char other[270];
	entry_t entry;
	u32 size, crc, other_size, other_crc;

	if (_is_own(path) || strlen(path) >= sizeof(_own_look[0]) || _own_count == ARRAY_SIZE(_own_look))
		return;
	strcpy(other, card_path(path));
	strcat(other, ".neu");
	if (file_exists(other))
		return;
	if (file_exists(card_path(path)))
	{
		if (!_file_crc(card_path(path), &size, &crc))
			return;
		if (package_find(package, path, &entry) && entry.size == size && entry.crc == crc)
			return;
		for (u32 i = 0; i < count; i++)
		{
			strcpy(other, sources[i]);
			strcat(other, "/");
			strcat(other, path);
			if (_file_crc(other, &other_size, &other_crc) && other_size == size && other_crc == crc)
				return;
		}
	}
	else if (!any)
		return;
	strcpy(_own_look[_own_count++], path);
}

static void _find_own_look(const package_t *package)
{
	static const char *folders[] = { "bootloader/res", "bootloader" };
	char sources[3][270], folder[270], path[270];
	u32 count = _look_sources(sources);
	bool any = false;
	DIR dir;
	FILINFO info;

	_own_count = 0;
	// If nothing of the look is there at all, it is not a choice but a card that was cleared.
	for (u32 check = 0; check < 2; check++)
		for (u32 i = 0; i < count; i++)
			for (u32 f = 0; f < ARRAY_SIZE(folders); f++)
			{
				strcpy(folder, sources[i]);
				strcat(folder, "/");
				strcat(folder, folders[f]);
				if (f_opendir(&dir, folder) != FR_OK)
					continue;
				while (f_readdir(&dir, &info) == FR_OK && info.fname[0])
				{
					if (info.fattrib & AM_DIR || strlen(info.fname) > 64)
						continue;
					strcpy(path, folders[f]);
					strcat(path, "/");
					strcat(path, info.fname);
					if (check)
						_check_look(package, path, sources, count, any);
					else
						any |= file_exists(card_path(path));
				}
				f_closedir(&dir);
			}
}

static void _make_folders(char *path)
{
	for (char *slash = strchr(path, '/'); slash; slash = strchr(slash + 1, '/'))
	{
		*slash = 0;
		f_mkdir(path);
		*slash = '/';
	}
}

static install_result_t _install_entry(entry_t *entry, u8 *buffer, u32 capacity)
{
	_make_folders(entry->name);
	if (entry->name[strlen(entry->name) - 1] == '/')
		return INSTALL_OK;
	if (_same_file(entry, buffer))
		return INSTALL_OK;

	u8 *data = package_extract(entry, buffer, capacity);
	if (!data)
		return INSTALL_DAMAGED;
	if (file_store(entry->name, data, entry->size) || file_store(entry->name, data, entry->size))
		return INSTALL_OK;
	return INSTALL_WRITE;
}

// The start menu of hekate holds the entry that leads back here, so it is replaced last.
// Until then an interrupted update can simply be started again.
install_result_t package_install(const package_t *package, progress_t progress, char *failed)
{
	entry_t entry;
	u32 capacity = 0, done = 0, shown = ~0u;
	const u8 *at = package->directory;
	for (u32 i = 0; i < package->count; i++)
	{
		at = _next(package, at, &entry);
		capacity = MAX(capacity, entry.size);
	}
	u8 *buffer = malloc(capacity + 1);
	bool own_entries = file_exists(card_path(OWN_ENTRIES));
	_find_own_look(package);

	install_result_t result = INSTALL_OK;
	for (u32 last = 0; last < 2 && result == INSTALL_OK; last++)
	{
		at = package->directory;
		for (u32 i = 0; i < package->count && result == INSTALL_OK; i++)
		{
			at = _next(package, at, &entry);
			if ((strcmp(entry.name, LAST_FILE) == 0) != last)
				continue;

			u32 percent = (u64)done * 100 / package->total;
			if (percent != shown)
				progress(shown = percent, entry.name);
			if (_is_own(entry.name))
				result = INSTALL_OK;
			else if (!own_entries || !file_exists(card_path(entry.name)) || (!last && strncmp(entry.name, MENU_FOLDER, strlen(MENU_FOLDER))))
			{
				// While Stock is in use, Vela's version of a file waits in another place.
				const char *place = card_path(entry.name);
				if (place != entry.name)
					strcpy(entry.name, place);
				result = _install_entry(&entry, buffer, capacity);
			}
			if (result != INSTALL_OK)
				strcpy(failed, entry.name);
			done += entry.size;
		}
	}
	free(buffer);
	if (result == INSTALL_OK)
		progress(100, "");
	return result;
}

static u32 _line_length(const char *line)
{
	u32 length = 0;
	while (line[length] && line[length] != '\n')
		length++;
	return length;
}

// Points to the value and tells where the section ends. at_end is where a new key belongs.
static const char *_ini_find(const char *text, const char *section, const char *key, u32 *length, const char **at_end)
{
	bool inside = false;
	u32 section_size = strlen(section), key_size = strlen(key);
	*at_end = NULL;

	for (const char *line = text; *line;)
	{
		u32 size = _line_length(line);
		if (line[0] == '[')
		{
			inside = size >= section_size + 2 && !memcmp(line + 1, section, section_size) && line[section_size + 1] == ']';
			if (inside)
				*at_end = line + size + (line[size] == '\n');
		}
		else if (inside)
		{
			u32 used = size;
			while (used && (line[used - 1] == '\r' || line[used - 1] == ' '))
				used--;
			if (used)
				*at_end = line + size + (line[size] == '\n');

			u32 i = key_size;
			while (i < used && line[i] == ' ')
				i++;
			if (used > key_size && !memcmp(line, key, key_size) && i < used && line[i] == '=')
			{
				i++;
				while (i < used && line[i] == ' ')
					i++;
				*length = used - i;
				return line + i;
			}
		}
		line += size + (line[size] == '\n');
	}
	return NULL;
}

bool ini_get(const char *text, const char *section, const char *key, char *value, u32 capacity)
{
	u32 length;
	const char *end, *found = text ? _ini_find(text, section, key, &length, &end) : NULL;
	if (!found || !length || length >= capacity)
		return false;
	memcpy(value, found, length);
	value[length] = 0;
	return true;
}

bool ini_set_file(const char *path, const char *section, const char *key, const char *value)
{
	u32 size, length = 0;
	char *text = (char *)file_load(path, &size);
	if (!text)
		return false;

	const char *end, *found = _ini_find(text, section, key, &length, &end);
	bool ok = false;
	if (found || end)
	{
		char *result = malloc(size + strlen(key) + strlen(value) + 8);
		u32 head = (found ? found : end) - text;
		memcpy(result, text, head);
		result[head] = 0;
		if (!found)
		{
			if (head && result[head - 1] != '\n')
				strcat(result, "\n");
			strcat(result, key);
			strcat(result, "=");
		}
		strcat(result, value);
		if (!found)
			strcat(result, "\n");
		strcat(result, text + head + length);
		ok = file_store(path, result, strlen(result));
		free(result);
	}
	free(text);
	return ok;
}

static bool _copy_file(const char *from, const char *to)
{
	u32 size;
	u8 *data = file_load(from, &size);
	bool ok = data && file_store(to, data, size);
	free(data);
	return ok;
}

// Copies a folder that is laid out like the SD card over the card itself.
static void _copy_over(char *folder, u32 root)
{
	DIR dir;
	FILINFO info;
	u32 length = strlen(folder);
	if (f_opendir(&dir, folder) != FR_OK)
		return;

	while (f_readdir(&dir, &info) == FR_OK && info.fname[0])
	{
		if (length + strlen(info.fname) + 2 > 256)
			continue;
		folder[length] = '/';
		strcpy(folder + length + 1, info.fname);
		if (info.fattrib & AM_DIR)
		{
			if (card_path(folder + root) == folder + root)
				f_mkdir(folder + root);
			_copy_over(folder, root);
		}
		else if (!_is_own(folder + root))
			_copy_file(folder, card_path(folder + root));
		folder[length] = 0;
	}
	f_closedir(&dir);
}

// Folder that belongs to a choice in einstellungen.ini, or false for the look of the package.
bool theme_folder(const char *key, const char *place, char *folder)
{
	char name[64];
	char *own = (char *)file_load(card_path("config/vela/einstellungen.ini"), NULL);
	bool found = ini_get(own, "vela", key, name, sizeof(name)) && !strchr(name, '/') && name[0] != '.';
	free(own);
	if (!found)
		return false;
	strcpy(folder, place);
	strcat(folder, name);
	return file_exists(folder);
}

static bool _replace(const char *path, const char *from, const char *to)
{
	u32 size;
	char *text = (char *)file_load(path, &size), *at = text;
	const u32 old = strlen(from), new = strlen(to);
	bool ok = true;
	if (text && strstr(text, from))
	{
		// Every replacement grows by at most the length of the new text.
		char *result = malloc(size + (size / old + 1) * new + 1), *out = result;
		for (char *hit; (hit = strstr(at, from)); at = hit + old)
		{
			memcpy(out, at, hit - at);
			memcpy(out + (hit - at), to, new);
			out += hit - at + new;
		}
		strcpy(out, at);
		ok = file_store(path, result, strlen(result));
		free(result);
	}
	free(text);
	return ok;
}

// RepairNX is called Vela Repair now. Entries that the user has moved or renamed stay where they are.
void rename_repair()
{
	const char *before = "bootloader/payloads/RepairNX.bin", *after = "bootloader/payloads/Vela-Repair.bin";
	bool ok = file_exists(before) && file_exists(after);
	char path[300];
	DIR dir;
	FILINFO info;

	if (!ok)
		return;
	ok = _replace(LAST_FILE, before, after) && _replace(LAST_FILE, "[RepairNX]", "[Vela Repair]");
	if (f_opendir(&dir, "bootloader/ini") == FR_OK)
	{
		while (ok && f_readdir(&dir, &info) == FR_OK && info.fname[0])
		{
			u32 length = strlen(info.fname);
			if (info.fattrib & AM_DIR || length < 4 || strcmp(info.fname + length - 4, ".ini"))
				continue;
			strcpy(path, MENU_FOLDER);
			strcat(path, info.fname);
			ok = _replace(path, before, after) && _replace(path, "[RepairNX]", "[Vela Repair]");
		}
		f_closedir(&dir);
	}
	if (ok)
		_remove(before);
}

// The package brings its own hekate_ipl.ini and system_settings.ini. The choices made in the
// Vela-Downloader are kept in einstellungen.ini and go back in here.
void restore_settings()
{
	static const struct { const char *name, *path, *section, *key; } settings[] = {
		{ "autoboot",      "bootloader/hekate_ipl.ini",             "config",     "autoboot" },
		{ "autoboot_list", "bootloader/hekate_ipl.ini",             "config",     "autoboot_list" },
		{ "usb30",         "atmosphere/config/system_settings.ini", "usb",        "usb30_force_enabled" },
		{ "cheats",        "atmosphere/config/system_settings.ini", "atmosphere", "dmnt_cheats_enabled_by_default" },
	};
	char value[64];

	char *own = (char *)file_load(card_path("config/vela/einstellungen.ini"), NULL);
	bool own_entries = file_exists(card_path(OWN_ENTRIES));
	for (u32 i = own_entries ? 2 : 0; own && i < ARRAY_SIZE(settings); i++) // The first two are about the entries.
		if (ini_get(own, "vela", settings[i].name, value, sizeof(value)))
			ini_set_file(card_path(settings[i].path), settings[i].section, settings[i].key, value);
	free(own);

	char folder[270];
	if (theme_folder("theme", THEMES, folder))
		_copy_over(folder, strlen(folder) + 1);
	if (theme_folder("hekate", HEKATE_THEMES, folder)) // Only for hekate, on top of the theme.
		_copy_over(folder, strlen(folder) + 1);
	else if (theme_folder("hekate", THEMES, folder)) // hekate can also look like another theme.
	{
		u32 root = strlen(folder) + 1;
		strcat(folder, "/bootloader");
		_copy_over(folder, root);
	}

	// The selected theme of Ultrahand can have new colors. Foreign themes stay as they are.
	char *config = (char *)file_load(card_path("config/ultrahand/config.ini"), NULL);
	if (ini_get(config, "ultrahand", "current_theme", value, sizeof(value)) && !strchr(value, '/'))
	{
		strcpy(folder, "config/ultrahand/themes/");
		strcat(folder, value);
		strcat(folder, ".ini");
		if (file_exists(folder))
			_copy_file(folder, card_path("config/ultrahand/theme.ini"));
	}
	free(config);
}

// Removes an entry from the start menu.
void menu_remove(const char *title)
{
	char *text = (char *)file_load(LAST_FILE, NULL);
	char name[64] = "[";
	strcat(name, title);
	strcat(name, "]");
	char *entry = text ? strstr(text, name) : NULL;
	if (entry)
	{
		char *next = strstr(entry + 1, "\n[");
		if (next)
			memmove(entry, next + 1, strlen(next + 1) + 1);
		else
			*entry = 0;
		file_store(LAST_FILE, text, strlen(text));
	}
	free(text);
}
