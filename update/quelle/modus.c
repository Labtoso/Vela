// Changes between Vela and Stock: hekate, Atmosphere and Ultrahand the way their developers ship them.
// config/vela/stock.txt names every file that differs, build.py writes it:
//   d <path>   belongs to the package. Stock has the version in config/vela/stock/ or none at all.
//   e <path>   belongs to the user. Vela and Stock each keep their own, an update leaves the one of Stock alone.
// Files of Vela wait in config/vela/modus/vela/, those that the user changed in Stock in config/vela/modus/stock_eigen/.
// Every step can be repeated, so a power loss only means to start again.
#include "paket.h"

#include <string.h>

#include <libs/fatfs/ff.h>
#include <mem/heap.h>

#define LIST    "config/vela/stock.txt"
#define SHIPPED "config/vela/stock/"
#define FOLDER  "config/vela/modus/"
#define ASIDE   FOLDER "vela/"
#define OWN     FOLDER "stock_eigen/"
#define RUNNING FOLDER "laeuft"
#define MENU    "bootloader/hekate_ipl.ini"

static char *_list; // Lines end with 0, the list with an empty line. NULL while Vela is in use.

static bool _read_list(char *text)
{
	if (!text)
		return false;
	for (char *c = text; *c; c++)
		if (*c == '\n')
			*c = 0;
	free(_list);
	_list = text;
	return true;
}

static char *_next(char *line) { return line + strlen(line) + 1; }

static char *_join(char *out, const char *folder, const char *path, const char *end)
{
	strcpy(out, folder);
	strcat(out, path);
	strcat(out, end);
	return out;
}

static void _parents(char *path)
{
	for (char *slash = strchr(path, '/'); slash; slash = strchr(slash + 1, '/'))
	{
		*slash = 0;
		f_mkdir(path);
		*slash = '/';
	}
}

static void _delete(char *path)
{
	DIR dir;
	FILINFO info;
	u32 length = strlen(path);

	if (f_stat(path, &info) != FR_OK)
		return;
	if (info.fattrib & AM_DIR && f_opendir(&dir, path) == FR_OK)
	{
		while (f_readdir(&dir, &info) == FR_OK && info.fname[0])
		{
			if (length + strlen(info.fname) + 2 > 512)
				continue;
			path[length] = '/';
			strcpy(path + length + 1, info.fname);
			_delete(path);
			path[length] = 0;
		}
		f_closedir(&dir);
	}
	f_chmod(path, 0, AM_RDO);
	f_unlink(path);
}

static bool _move(const char *from, char *to)
{
	_parents(to);
	return f_rename(from, to) == FR_OK;
}

// Where a file of Vela belongs right now.
const char *card_path(const char *path)
{
	static char aside[300];
	for (char *line = _list; line && *line; line = _next(line))
	{
		u32 size = strlen(line + 2);
		if (!strncmp(path, line + 2, size) && (!path[size] || path[size] == '/'))
			return _join(aside, ASIDE, path, "");
	}
	return path;
}

// Reads the list if Stock is in use, the one of the new version if there is a package.
bool mode_open(const package_t *package)
{
	entry_t entry;
	if (!file_exists(STOCK_ON))
		return true;
	if (package && package_find(package, LIST, &entry))
	{
		char *text = calloc(1, entry.size + 2);
		return package_extract(&entry, (u8 *)text, entry.size) && _read_list(text);
	}
	return _read_list((char *)file_load(LIST, NULL));
}

static bool _set_aside(const char *path)
{
	char aside[512], missing[512];
	_join(aside, ASIDE, path, "");
	_join(missing, ASIDE, path, ".fehlt");
	if (file_exists(aside) || file_exists(missing))
		return true;
	if (file_exists(path))
		return _move(path, aside);
	_parents(missing);
	return file_store(missing, "", 0);
}

static bool _provide(const char *line)
{
	char path[512], own[512], shipped[512];
	u32 size;
	strcpy(path, line + 2);
	_join(own, OWN, path, "");
	_join(shipped, SHIPPED, path, "");

	if (line[0] == 'e')
	{
		if (file_exists(path))
			return true;
		_parents(path);
		if (file_exists(own))
			return f_rename(own, path) == FR_OK;
	}
	if (!file_exists(shipped))
	{
		_delete(path);
		// A folder that only Vela uses goes too. This fails as long as there is something in it.
		char *slash = strrchr(path, '/');
		if (slash)
		{
			*slash = 0;
			f_unlink(path);
		}
		return true;
	}
	_parents(path);
	u8 *data = file_load(shipped, &size);
	bool ok = data && file_store(path, data, size);
	free(data);
	return ok;
}

static bool _give_back(const char *line)
{
	char path[512], aside[512], missing[512], own[512];
	strcpy(path, line + 2);
	_join(aside, ASIDE, path, "");
	_join(missing, ASIDE, path, ".fehlt");
	_join(own, OWN, path, "");
	bool found = file_exists(aside);

	if (!found && !file_exists(missing))
		return true;
	if (found)
		f_unlink(missing);
	if (file_exists(path))
	{
		if (line[0] == 'e')
		{
			_delete(own);
			if (!_move(path, own))
				return false;
		}
		else
			_delete(path);
	}
	if (found)
		return _move(aside, path);
	f_unlink(missing);
	return true;
}

// Before an update: also takes away what is new in the list.
bool mode_set_aside()
{
	for (char *line = _list; line && *line; line = _next(line))
		if (!_set_aside(line + 2))
			return false;
	return true;
}

bool mode_provide()
{
	for (char *line = _list; line && *line; line = _next(line))
		if (!_provide(line))
			return false;
	return true;
}

// The start menu comes last in the list, its entry leads back here until then.
bool mode_switch(bool stock, progress_t progress, char *failed)
{
	char path[512];
	u32 count = 0, done = 0;

	strcpy(failed, LIST);
	if (!_read_list((char *)file_load(LIST, NULL)))
		return false;
	for (char *line = _list; *line; line = _next(line))
		count++;

	// What still lies there is from a card that was set up anew.
	if (stock && !file_exists(STOCK_ON) && !file_exists(RUNNING))
		_delete(strcpy(path, FOLDER "vela"));
	if (!file_store(RUNNING, "", 0))
		return false;

	for (char *line = _list; *line; line = _next(line))
	{
		progress(done++ * 100 / count, line + 2);
		if (!strcmp(line + 2, MENU))
			menu_remove("Umstellung");
		if (stock ? !_set_aside(line + 2) || !_provide(line) : !_give_back(line))
		{
			strncpy(failed, line + 2, 255);
			failed[255] = 0;
			return false;
		}
	}

	if (stock && !file_store(STOCK_ON, "", 0))
		return false;
	if (!stock)
		f_unlink(STOCK_ON);
	f_unlink(TO_STOCK);
	f_unlink(TO_VELA);
	f_unlink(RUNNING);
	progress(100, "");
	return true;
}
