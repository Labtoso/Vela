/*
 * Boot entry manager for Nyx: delete, reorder and move entries between
 * Launch (hekate_ipl.ini) and More Configs (bootloader/ini).
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms and conditions of the GNU General Public License,
 * version 2, as published by the Free Software Foundation.
 *
 * This program is distributed in the hope it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE.  See the GNU General Public License for
 * more details.
 */

#include <stdlib.h>
#include <string.h>

#include <bdk.h>

#include "gui.h"
#include "gui_boot_entries.h"
#include "../config.h"
#include <libs/fatfs/ff.h>

#define MAIN_INI      "bootloader/hekate_ipl.ini"
#define MORE_DIR      "bootloader/ini"
#define MORE_INI      "bootloader/ini/00_emummc.ini"
#define DEFAULTS_DIR  "config/vela/boot_defaults"
#define KEEP_MARKER   "config/vela/eigene_eintraege"
#define UPDATE_ENTRY  "Update/Install" // Placed and removed by the updater.

#define MAX_FILES     (DIR_MAX_ENTRIES + 2)
#define MAX_PARTS     512
#define MAX_INI_SIZE  SZ_1M
#define NAME_LEN      128
#define PATH_LEN      320

enum { LIST_MAIN = 0, LIST_MORE = 1, LIST_COUNT };

typedef struct _ini_file_t
{
	char path[PATH_LEN];
	u32  list;
	bool dirty;
	s32  growth; // Files that receive an entry are written before the ones that lose it.
} ini_file_t;

// A file is split into parts. Every byte belongs to exactly one, so comments and unknown keys survive.
typedef struct _ini_part_t
{
	char name[NAME_LEN];
	char *text;
	u32  len;
	u32  file;
	u32  id;
	bool entry; // The bootloader counts it.
	bool shown; // It can be edited here.
} ini_part_t;

typedef struct _boot_set_t
{
	ini_file_t files[MAX_FILES];
	u32 file_count;
	ini_part_t parts[MAX_PARTS];
	u32 part_count;
	u32 next_id;
} boot_set_t;

typedef struct _auto_boot_t
{
	u32 id;
	u32 idx;
	u32 list;
} auto_boot_t;

static boot_set_t *set = NULL;

/* ------------------------------ Reading ------------------------------ */

static u32 _line_len(const char *text, u32 left)
{
	u32 len = 0;
	while (len < left && text[len] != '\n')
		len++;

	return len < left ? len + 1 : len;
}

// Length like ini_parse() sees it: with the newline, without carriage returns.
static u32 _line_visible_len(const char *line, u32 len)
{
	u32 visible = 0;
	for (u32 i = 0; i < len; i++)
		if (line[i] != '\r')
			visible++;

	return visible;
}

static bool _is_header(const char *line, u32 len)
{
	return line[0] == '[' && _line_visible_len(line, len) > 2;
}

static char *_text_dup(const char *text, u32 len)
{
	char *copy = malloc(len + 1);
	memcpy(copy, text, len);
	copy[len] = 0;

	return copy;
}

static u32 _header_offset(const ini_part_t *part)
{
	u32 pos = 0;
	while (pos < part->len)
	{
		u32 len = _line_len(part->text + pos, part->len - pos);
		if (_is_header(part->text + pos, len))
			break;
		pos += len;
	}

	return pos;
}

// Only keys up to the first comment, caption or empty line count, same as in ini_parse().
static bool _is_tool(const ini_part_t *part)
{
	u32 pos = _header_offset(part);
	pos += _line_len(part->text + pos, part->len - pos);
	while (pos < part->len)
	{
		const char *line = part->text + pos;
		u32 len = _line_len(line, part->len - pos);
		if (_line_visible_len(line, len) < 2 || line[0] == '#' || line[0] == '{')
			break;
		if (len > 5 && !memcmp(line, "tool=", 5))
			return line[5] == '1';
		pos += len;
	}

	return false;
}

static bool _add_part(boot_set_t *bs, u32 file, const char *text, u32 len, const char *header, u32 header_len)
{
	if (!len)
		return true;
	if (bs->part_count >= MAX_PARTS)
		return false;

	ini_part_t *part = &bs->parts[bs->part_count++];
	memset(part, 0, sizeof(ini_part_t));
	part->text = _text_dup(text, len);
	part->len  = len;
	part->file = file;
	part->id   = ++bs->next_id;

	if (header)
	{
		u32 i = 0;
		for (u32 k = header[1] == ' ' ? 2 : 1; k < header_len && header[k] != ']' && header[k] != '\n' && i < NAME_LEN - 1; k++)
			if (header[k] != '\r')
				part->name[i++] = header[k];
		if (i && part->name[i - 1] == ' ')
			part->name[i - 1] = 0;

		part->entry = strcmp(part->name, "config") != 0;
		part->shown = part->entry;
		if (bs->files[file].list == LIST_MORE)
			part->shown = part->shown && !_is_tool(part);
		else if (!strcmp(part->name, UPDATE_ENTRY))
			part->shown = false;
	}

	return true;
}

static bool _split(boot_set_t *bs, u32 file, const char *text, u32 size)
{
	u32 part_start = 0;
	u32 header = 0;
	u32 header_len = 0;
	bool has_header = false;
	u32 comment = size; // Start of the comment lines right above.

	for (u32 pos = 0; pos < size; )
	{
		u32 len = _line_len(text + pos, size - pos);
		if (_is_header(text + pos, len))
		{
			u32 start = comment < pos ? comment : pos;
			if (!_add_part(bs, file, text + part_start, start - part_start, has_header ? text + header : NULL, header_len))
				return false;
			part_start = start;
			header     = pos;
			header_len = len;
			has_header = true;
			comment    = size;
		}
		else if (text[pos] == '#')
		{
			if (comment == size)
				comment = pos;
		}
		else
			comment = size;
		pos += len;
	}

	return _add_part(bs, file, text + part_start, size - part_start, has_header ? text + header : NULL, header_len);
}

// Returns the content, NULL on error. An empty file is valid.
static char *_read_file(const char *path, u32 *size)
{
	FIL fp;
	UINT br = 0;

	if (f_open(&fp, path, FA_READ) != FR_OK)
		return NULL;

	*size = f_size(&fp);
	char *buf = NULL;
	if (*size <= MAX_INI_SIZE)
	{
		buf = malloc(*size + 1);
		if (f_read(&fp, buf, *size, &br) != FR_OK || br != *size)
		{
			free(buf);
			buf = NULL;
		}
	}
	f_close(&fp);

	return buf;
}

static bool _load_file(boot_set_t *bs, const char *path, u32 list)
{
	u32 size = 0;
	if (bs->file_count >= MAX_FILES || strlen(path) >= PATH_LEN)
		return false;

	char *text = _read_file(path, &size);
	if (!text)
		return false;

	ini_file_t *file = &bs->files[bs->file_count];
	memset(file, 0, sizeof(ini_file_t));
	strcpy(file->path, path);
	file->list = list;

	bool res = _split(bs, bs->file_count++, text, size);
	free(text);

	return res;
}

static void _set_free(boot_set_t *bs)
{
	if (!bs)
		return;

	for (u32 i = 0; i < bs->part_count; i++)
		free(bs->parts[i].text);
	free(bs);
}

static boot_set_t *_set_load(const char *main_ini, const char *more_dir)
{
	boot_set_t *bs = zalloc(sizeof(boot_set_t));
	char path[PATH_LEN];

	if (!_load_file(bs, main_ini, LIST_MAIN))
		goto error;

	// Same order as in ini_parse(). A missing folder means no entries.
	dirlist_t *files = dirlist(more_dir, "*.ini", DIR_ASCII_ORDER);
	if (files)
	{
		for (u32 i = 0; files->name[i]; i++)
		{
			s_printf(path, "%s/%s", more_dir, files->name[i]);
			if (!_load_file(bs, path, LIST_MORE))
			{
				free(files);
				goto error;
			}
		}
		free(files);
	}

	return bs;

error:
	_set_free(bs);

	return NULL;
}

/* ------------------------------ Changing ------------------------------ */

static u32 _part_list(const boot_set_t *bs, u32 idx)
{
	return bs->files[bs->parts[idx].file].list;
}

static s32 _find_id(const boot_set_t *bs, u32 id)
{
	for (u32 i = 0; i < bs->part_count; i++)
		if (bs->parts[i].id == id)
			return i;

	return -1;
}

static u32 _count_shown(const boot_set_t *bs, u32 list)
{
	u32 count = 0;
	for (u32 i = 0; i < bs->part_count; i++)
		if (bs->parts[i].shown && _part_list(bs, i) == list)
			count++;

	return count;
}

static void _auto_find(const boot_set_t *bs, auto_boot_t *ab, u32 idx, u32 list)
{
	ab->id   = 0;
	ab->idx  = idx;
	ab->list = list;

	u32 count = 0;
	for (u32 i = 0; idx && i < bs->part_count; i++)
	{
		if (!bs->parts[i].entry || _part_list(bs, i) != (list ? LIST_MORE : LIST_MAIN))
			continue;
		if (++count == idx)
		{
			ab->id = bs->parts[i].id;
			break;
		}
	}
}

// Follows the entry to its new place. A deleted one turns auto boot off.
static void _auto_update(const boot_set_t *bs, auto_boot_t *ab)
{
	if (!ab->id)
		return;

	u32 count[LIST_COUNT] = { 0, 0 };
	for (u32 i = 0; i < bs->part_count; i++)
	{
		if (!bs->parts[i].entry)
			continue;
		u32 list = _part_list(bs, i);
		count[list]++;
		if (bs->parts[i].id == ab->id)
		{
			ab->idx  = count[list];
			ab->list = list;
			return;
		}
	}
	ab->idx  = 0;
	ab->list = 0;
}

static s32 _config_part(const boot_set_t *bs)
{
	for (u32 i = 0; i < bs->part_count; i++)
		if (_part_list(bs, i) == LIST_MAIN && !strcmp(bs->parts[i].name, "config"))
			return i;

	return -1;
}

static bool _is_auto_key(const char *line, u32 len)
{
	return (len >= 9 && !memcmp(line, "autoboot=", 9)) || (len >= 14 && !memcmp(line, "autoboot_list=", 14));
}

static void _config_read(const boot_set_t *bs, u32 *idx, u32 *list)
{
	*idx  = 0;
	*list = 0;

	s32 cfg = _config_part(bs);
	if (cfg < 0)
		return;

	const ini_part_t *part = &bs->parts[cfg];
	for (u32 pos = 0; pos < part->len; )
	{
		const char *line = part->text + pos;
		u32 len = _line_len(line, part->len - pos);
		if (_is_auto_key(line, len))
		{
			if (line[8] == '=')
				*idx = atoi(line + 9);
			else
				*list = atoi(line + 14);
		}
		pos += len;
	}
}

static void _config_write(boot_set_t *bs, u32 idx, u32 list)
{
	s32 cfg = _config_part(bs);
	if (cfg < 0)
		return;

	ini_part_t *part = &bs->parts[cfg];
	char *text = malloc(part->len + 64);
	u32 out = 0;

	u32 header = _header_offset(part);
	u32 pos = header + _line_len(part->text + header, part->len - header);
	memcpy(text, part->text, pos);
	out = pos;
	if (text[out - 1] != '\n')
		text[out++] = '\n';
	s_printf(text + out, "autoboot=%d\nautoboot_list=%d\n", idx, list);
	out += strlen(text + out);

	while (pos < part->len)
	{
		u32 len = _line_len(part->text + pos, part->len - pos);
		if (!_is_auto_key(part->text + pos, len))
		{
			memcpy(text + out, part->text + pos, len);
			out += len;
		}
		pos += len;
	}
	text[out] = 0;

	free(part->text);
	part->text = text;
	part->len  = out;
	bs->files[part->file].dirty = true;
}

static void _part_move(boot_set_t *bs, u32 from, u32 to)
{
	ini_part_t *tmp = malloc(sizeof(ini_part_t));
	memcpy(tmp, &bs->parts[from], sizeof(ini_part_t));

	for (; from < to; from++)
		memcpy(&bs->parts[from], &bs->parts[from + 1], sizeof(ini_part_t));
	for (; from > to; from--)
		memcpy(&bs->parts[from], &bs->parts[from - 1], sizeof(ini_part_t));

	memcpy(&bs->parts[to], tmp, sizeof(ini_part_t));
	free(tmp);
}

static void _part_set_file(boot_set_t *bs, u32 idx, u32 file)
{
	ini_part_t *part = &bs->parts[idx];
	bs->files[part->file].dirty   = true;
	bs->files[part->file].growth -= part->len;
	bs->files[file].dirty         = true;
	bs->files[file].growth       += part->len;
	part->file = file;
}

static void _part_delete(boot_set_t *bs, u32 idx)
{
	ini_part_t *part = &bs->parts[idx];
	bs->files[part->file].dirty   = true;
	bs->files[part->file].growth -= part->len;
	free(part->text);

	bs->part_count--;
	for (u32 i = idx; i < bs->part_count; i++)
		memcpy(&bs->parts[i], &bs->parts[i + 1], sizeof(ini_part_t));
}

// Own file for More Configs. The downloader never overwrites it, unlike the ones of other systems.
static s32 _more_file(boot_set_t *bs)
{
	for (u32 i = 0; i < bs->file_count; i++)
		if (!strcasecmp(bs->files[i].path, MORE_INI))
			return i;

	if (bs->file_count >= MAX_FILES)
		return -1;

	// Keep files in the order the bootloader reads them.
	u32 pos = bs->file_count;
	for (u32 i = 0; i < bs->file_count; i++)
	{
		if (bs->files[i].list == LIST_MORE && strcmp(bs->files[i].path, MORE_INI) > 0)
		{
			pos = i;
			break;
		}
	}
	for (u32 i = bs->file_count; i > pos; i--)
		memcpy(&bs->files[i], &bs->files[i - 1], sizeof(ini_file_t));
	for (u32 i = 0; i < bs->part_count; i++)
		if (bs->parts[i].file >= pos)
			bs->parts[i].file++;
	bs->file_count++;

	memset(&bs->files[pos], 0, sizeof(ini_file_t));
	strcpy(bs->files[pos].path, MORE_INI);
	bs->files[pos].list = LIST_MORE;

	return pos;
}

// Puts a part at the end of a file, but in front of the entry of the updater.
static bool _part_to_file(boot_set_t *bs, u32 idx, u32 file)
{
	u32 to = 0;
	for (u32 i = 0; i < bs->part_count; i++)
	{
		if (i == idx || bs->parts[i].file > file)
			continue;
		if (bs->files[file].list == LIST_MAIN && !strcmp(bs->parts[i].name, UPDATE_ENTRY))
			continue;
		to = i + 1;
	}

	_part_set_file(bs, idx, file);
	_part_move(bs, idx, to > idx ? to - 1 : to);

	return true;
}

static s32 _shown_neighbor(const boot_set_t *bs, u32 idx, s32 dir)
{
	for (s32 i = (s32)idx + dir; i >= 0 && i < (s32)bs->part_count; i += dir)
		if (bs->parts[i].shown && _part_list(bs, i) == _part_list(bs, idx))
			return i;

	return -1;
}

static bool _entry_shift(boot_set_t *bs, u32 id, s32 dir)
{
	s32 idx = _find_id(bs, id);
	if (idx < 0)
		return false;

	s32 other = _shown_neighbor(bs, idx, dir);
	if (other < 0)
		return false;

	// The order across files follows their names, so gather everything in one file first.
	if (bs->parts[idx].file != bs->parts[other].file)
	{
		u32 other_id = bs->parts[other].id;
		s32 file = _more_file(bs);
		if (file < 0)
			return false;

		u32 count = 0;
		u32 *ids = malloc(sizeof(u32) * MAX_PARTS);
		for (u32 i = 0; i < bs->part_count; i++)
			if (bs->parts[i].shown && _part_list(bs, i) == LIST_MORE)
				ids[count++] = bs->parts[i].id;
		for (u32 i = 0; i < count; i++)
			_part_to_file(bs, _find_id(bs, ids[i]), file);
		free(ids);

		idx   = _find_id(bs, id);
		other = _find_id(bs, other_id);
	}

	ini_part_t *tmp = malloc(sizeof(ini_part_t));
	memcpy(tmp, &bs->parts[idx], sizeof(ini_part_t));
	memcpy(&bs->parts[idx], &bs->parts[other], sizeof(ini_part_t));
	memcpy(&bs->parts[other], tmp, sizeof(ini_part_t));
	free(tmp);
	bs->files[bs->parts[idx].file].dirty = true;

	return true;
}

static bool _entry_to_other_list(boot_set_t *bs, u32 id)
{
	s32 file = _more_file(bs);
	s32 idx  = _find_id(bs, id);
	if (idx < 0 || file < 0)
		return false;

	// hekate_ipl.ini is always the first file.
	return _part_to_file(bs, idx, _part_list(bs, idx) == LIST_MAIN ? (u32)file : 0);
}

// Adds shipped entries that no longer exist under their name. Returns how many, -1 on error.
static s32 _restore_defaults(boot_set_t *bs)
{
	boot_set_t *def = _set_load(DEFAULTS_DIR"/hekate_ipl.ini", DEFAULTS_DIR"/ini");
	if (!def)
		return -1;

	s32 added = 0;
	s32 more_file = _more_file(bs);
	for (u32 i = 0; i < def->part_count; i++)
	{
		ini_part_t *part = &def->parts[i];
		bool found = !part->entry;
		for (u32 k = 0; !found && k < bs->part_count; k++)
			found = bs->parts[k].entry && !strcmp(bs->parts[k].name, part->name);
		if (found)
			continue;

		if (more_file < 0 || bs->part_count >= MAX_PARTS)
		{
			added = -1;
			break;
		}

		u32 file = _part_list(def, i) == LIST_MAIN ? 0 : (u32)more_file;
		u32 idx = bs->part_count++;
		memcpy(&bs->parts[idx], part, sizeof(ini_part_t));
		bs->parts[idx].text = _text_dup(part->text, part->len);
		bs->parts[idx].id   = ++bs->next_id;
		bs->parts[idx].file = file;
		_part_to_file(bs, idx, file);
		added++;
	}
	_set_free(def);

	return added;
}

/* ------------------------------ Writing ------------------------------ */

static bool _write_checked(const char *path, const char *text, u32 size)
{
	FIL fp;
	UINT bw = 0;

	if (f_open(&fp, path, FA_CREATE_ALWAYS | FA_WRITE) != FR_OK)
		return false;
	bool res = f_write(&fp, text, size, &bw) == FR_OK && bw == size;
	res = f_close(&fp) == FR_OK && res;
	if (!res)
		return false;

	u32 check_size = 0;
	char *check = _read_file(path, &check_size);
	res = check && check_size == size && !memcmp(check, text, size);
	free(check);

	return res;
}

static bool _save_file(const boot_set_t *bs, u32 file)
{
	const char *path = bs->files[file].path;
	char tmp_path[PATH_LEN + 8];
	u32 size = 0;

	for (u32 i = 0; i < bs->part_count; i++)
		if (bs->parts[i].file == file)
			size += bs->parts[i].len + 2;

	char *text = malloc(size + 1);
	size = 0;
	for (u32 i = 0; i < bs->part_count; i++)
	{
		if (bs->parts[i].file != file)
			continue;

		// Separate entries with an empty line.
		if (size && text[size - 1] != '\n')
			text[size++] = '\n';
		if (size > 1 && text[size - 2] != '\n' && !(size > 2 && text[size - 2] == '\r' && text[size - 3] == '\n'))
			text[size++] = '\n';
		memcpy(text + size, bs->parts[i].text, bs->parts[i].len);
		size += bs->parts[i].len;
	}

	// The old file is replaced only after the new one is complete on the card.
	s_printf(tmp_path, "%s.new", path);
	bool res = _write_checked(tmp_path, text, size);
	free(text);

	if (res)
	{
		f_chmod(path, 0, AM_RDO);
		FRESULT fr = f_unlink(path);
		res = (fr == FR_OK || fr == FR_NO_FILE) && f_rename(tmp_path, path) == FR_OK;
	}
	else
		f_unlink(tmp_path);

	return res;
}

static bool _set_save(boot_set_t *bs)
{
	// Tells the updater to leave the entries alone.
	f_mkdir("config");
	f_mkdir("config/vela");
	if (f_stat(KEEP_MARKER, NULL) != FR_OK && !_write_checked(KEEP_MARKER, "", 0))
		return false;
	f_mkdir(MORE_DIR);

	// An interrupted move leaves an entry twice, but never loses it.
	for (u32 pass = 0; pass < 2; pass++)
	{
		for (u32 i = 0; i < bs->file_count; i++)
		{
			ini_file_t *file = &bs->files[i];
			if (!file->dirty || (file->growth > 0) != (pass == 0))
				continue;
			if (!_save_file(bs, i))
				return false;
			file->dirty  = false;
			file->growth = 0;
		}
	}

	return true;
}

/* ------------------------------ Window ------------------------------ */

typedef enum
{
	ACT_UP,
	ACT_DOWN,
	ACT_LIST,
	ACT_DELETE,
	ACT_RESTORE
} entry_action_t;

typedef struct _entries_gui_t
{
	lv_obj_t *win;
	lv_obj_t *list[LIST_COUNT];
	lv_obj_t *btn[4];
	lv_obj_t *btn_list_label;
	lv_obj_t *status;
	u32 selected;
	lv_action_t closed;
} entries_gui_t;

static entries_gui_t gui;

static void _btn_enable(lv_obj_t *btn, bool enable)
{
	lv_btn_set_state(btn, enable ? LV_BTN_STATE_REL : LV_BTN_STATE_INA);
	lv_obj_set_click(btn, enable);
}

static u32 _launch_slots()
{
	return n_cfg.entries_5_col ? 10 : 8;
}

static void _refresh_buttons()
{
	s32 idx = set && gui.selected ? _find_id(set, gui.selected) : -1;

	_btn_enable(gui.btn[ACT_UP],     idx >= 0 && _shown_neighbor(set, idx, -1) >= 0);
	_btn_enable(gui.btn[ACT_DOWN],   idx >= 0 && _shown_neighbor(set, idx,  1) >= 0);
	_btn_enable(gui.btn[ACT_LIST],   idx >= 0);
	_btn_enable(gui.btn[ACT_DELETE], idx >= 0);

	bool in_more = idx >= 0 && _part_list(set, idx) == LIST_MORE;
	lv_label_set_static_text(gui.btn_list_label, in_more ? SYMBOL_LEFT"  To Launch" : SYMBOL_RIGHT"  To More Configs");
}

static lv_res_t _entry_select_action(lv_obj_t *btn)
{
	gui.selected = lv_obj_get_free_num(btn);

	for (u32 i = 0; i < LIST_COUNT; i++)
	{
		lv_obj_t *row = NULL;
		while ((row = lv_list_get_next_btn(gui.list[i], row)))
			lv_btn_set_state(row, lv_obj_get_free_num(row) == gui.selected ? LV_BTN_STATE_TGL_REL : LV_BTN_STATE_REL);
	}

	lv_label_set_static_text(gui.status, "Changes are saved to the SD card right away.");
	_refresh_buttons();

	return LV_RES_OK;
}

static void _refresh_lists()
{
	lv_obj_t *selected = NULL;

	for (u32 i = 0; i < LIST_COUNT; i++)
		lv_list_clean(gui.list[i]);

	for (u32 i = 0; set && i < set->part_count; i++)
	{
		if (!set->parts[i].shown)
			continue;

		lv_obj_t *row = lv_list_add(gui.list[_part_list(set, i)], NULL, set->parts[i].name, _entry_select_action);
		lv_obj_set_free_num(row, set->parts[i].id);
		if (set->parts[i].id == gui.selected)
		{
			lv_btn_set_state(row, LV_BTN_STATE_TGL_REL);
			selected = row;
		}
	}

	if (selected)
		lv_list_focus(selected, false);
	else
		gui.selected = 0;

	_refresh_buttons();
}

static void _reload()
{
	_set_free(set);
	set = _set_load(MAIN_INI, MORE_DIR);
}

static void _run_action(entry_action_t action)
{
	auto_boot_t ab_file, ab_mem;
	u32 idx = 0;
	u32 list = 0;
	s32 added = 0;
	bool changed = false;
	const char *text = NULL;

	if (sd_mount())
	{
		lv_label_set_static_text(gui.status, SYMBOL_WARNING"  The SD card can't be read.");
		return;
	}

	if (!set)
		_reload();
	if (!set)
	{
		text = SYMBOL_WARNING"  The boot entries can't be read.";
		goto out;
	}

	_config_read(set, &idx, &list);
	_auto_find(set, &ab_file, idx, list);
	_auto_find(set, &ab_mem, h_cfg.autoboot, h_cfg.autoboot_list);

	s32 part = _find_id(set, gui.selected);

	switch (action)
	{
	case ACT_UP:
	case ACT_DOWN:
		changed = _entry_shift(set, gui.selected, action == ACT_UP ? -1 : 1);
		text = "Moved.";
		break;
	case ACT_LIST:
		if (part >= 0 && _count_shown(set, !_part_list(set, part)) >= _launch_slots())
		{
			text = SYMBOL_WARNING"  The other list is full.";
			break;
		}
		changed = _entry_to_other_list(set, gui.selected);
		text = "Moved.";
		break;
	case ACT_DELETE:
		if (part >= 0)
		{
			_part_delete(set, part);
			gui.selected = 0;
			changed = true;
		}
		text = "Deleted.";
		break;
	case ACT_RESTORE:
		added = _restore_defaults(set);
		changed = added > 0;
		if (added < 0)
			text = SYMBOL_WARNING"  The original entries can't be read.";
		else
			text = added ? "The original entries are back." : "No original entry is missing.";
		break;
	}

	if (changed)
	{
		_auto_update(set, &ab_file);
		_auto_update(set, &ab_mem);
		if (ab_file.idx != idx || ab_file.list != list)
			_config_write(set, ab_file.idx, ab_file.list);

		if (_set_save(set))
		{
			h_cfg.autoboot      = ab_mem.idx;
			h_cfg.autoboot_list = ab_mem.list;
		}
		else
		{
			text = SYMBOL_WARNING"  Saving failed. Check the free space on the SD card.";
			gui.selected = 0;
			_reload();
		}
	}
	else if (action == ACT_RESTORE)
		_reload(); // Drop a file that was only prepared.

out:
	sd_unmount();
	_refresh_lists();
	lv_label_set_static_text(gui.status, text);
}

static lv_res_t _action_up(lv_obj_t *btn)
{
	_run_action(ACT_UP);
	return LV_RES_OK;
}

static lv_res_t _action_down(lv_obj_t *btn)
{
	_run_action(ACT_DOWN);
	return LV_RES_OK;
}

static lv_res_t _action_list(lv_obj_t *btn)
{
	_run_action(ACT_LIST);
	return LV_RES_OK;
}

static lv_res_t _action_restore(lv_obj_t *btn)
{
	_run_action(ACT_RESTORE);
	return LV_RES_OK;
}

static void _delete_ask(bool again);

static lv_res_t _delete_first_action(lv_obj_t *btns, const char *txt)
{
	bool confirmed = lv_btnm_get_pressed(btns) == 0;

	nyx_mbox_action(btns, txt);
	if (confirmed)
		_delete_ask(true);

	return LV_RES_INV;
}

static lv_res_t _delete_second_action(lv_obj_t *btns, const char *txt)
{
	bool confirmed = lv_btnm_get_pressed(btns) == 1;

	nyx_mbox_action(btns, txt);
	if (confirmed)
		_run_action(ACT_DELETE);

	return LV_RES_INV;
}

// Asks twice. The buttons trade places, so that tapping the same spot twice deletes nothing.
static void _delete_ask(bool again)
{
	static const char *mbox_btn_first[]  = { "\222Delete", "\222Cancel", "" };
	static const char *mbox_btn_second[] = { "\222Cancel", "\222Delete", "" };

	s32 idx = set ? _find_id(set, gui.selected) : -1;
	if (idx < 0)
		return;

	lv_obj_t *dark_bg = lv_obj_create(lv_scr_act(), NULL);
	lv_obj_set_style(dark_bg, &mbox_darken);
	lv_obj_set_size(dark_bg, LV_HOR_RES, LV_VER_RES);

	char text[NAME_LEN + 128];
	s_printf(text, again ? "Really delete \"%s\"?\n\nIt disappears from the menu right away." :
			       "Delete \"%s\"?\n\nOnly the boot entry is removed, no other files.", set->parts[idx].name);

	lv_obj_t *mbox = lv_mbox_create(dark_bg, NULL);
	lv_mbox_set_text(mbox, text);
	lv_mbox_add_btns(mbox, again ? mbox_btn_second : mbox_btn_first, again ? _delete_second_action : _delete_first_action);
	lv_obj_set_width(mbox, LV_HOR_RES / 9 * 5);
	lv_obj_align(mbox, NULL, LV_ALIGN_CENTER, 0, 0);
	lv_obj_set_top(mbox, true);
}

static lv_res_t _action_delete(lv_obj_t *btn)
{
	_delete_ask(false);
	return LV_RES_OK;
}

static lv_res_t _win_close_action(lv_obj_t *btn)
{
	lv_action_t closed = gui.closed;

	_set_free(set);
	set = NULL;

	lv_obj_del(lv_win_get_from_btn(btn));
	close_btn = NULL;

	if (closed)
		closed(NULL);

	return LV_RES_INV;
}

void create_win_boot_entries(lv_action_t closed)
{
	static const char *titles[LIST_COUNT] = { "Launch", "More Configs" };
	static const char *labels[4] = { SYMBOL_UP"  Up", SYMBOL_DOWN"  Down", SYMBOL_RIGHT"  To More Configs", SYMBOL_TRASH"  Delete" };
	static const lv_action_t actions[4] = { _action_up, _action_down, _action_list, _action_delete };
	static const u16 widths[4] = { 240, 240, 420, 228 };

	lv_theme_t *th = lv_theme_get_current();

	memset(&gui, 0, sizeof(gui));
	gui.closed = closed;
	gui.win = nyx_create_standard_window(SYMBOL_EDIT" Boot Entries", _win_close_action);
	lv_win_add_btn(gui.win, NULL, SYMBOL_REFRESH" Restore Originals", _action_restore);

	// Fixed page, only the lists scroll.
	lv_cont_set_fit(lv_page_get_scrl(lv_win_get_content(gui.win)), false, false);
	lv_page_set_scrl_height(lv_win_get_content(gui.win), 572);

	for (u32 i = 0; i < LIST_COUNT; i++)
	{
		u32 x = i * 612;

		lv_obj_t *title = lv_label_create(gui.win, NULL);
		lv_obj_set_style(title, th->label.prim);
		lv_label_set_static_text(title, titles[i]);
		lv_obj_set_pos(title, x + 4, 8);

		gui.list[i] = lv_list_create(gui.win, NULL);
		lv_obj_set_size(gui.list[i], 588, 384);
		lv_obj_set_pos(gui.list[i], x, 56);
	}

	u32 x = 0;
	for (u32 i = 0; i < 4; i++)
	{
		gui.btn[i] = lv_btn_create(gui.win, NULL);
		lv_btn_set_fit(gui.btn[i], false, false);
		lv_obj_set_size(gui.btn[i], widths[i], 64);
		lv_obj_set_pos(gui.btn[i], x, 460);
		lv_btn_set_action(gui.btn[i], LV_BTN_ACTION_CLICK, actions[i]);

		lv_obj_t *label = lv_label_create(gui.btn[i], NULL);
		lv_label_set_static_text(label, labels[i]);
		if (i == ACT_LIST)
			gui.btn_list_label = label;
		x += widths[i] + 24;
	}

	gui.status = lv_label_create(gui.win, NULL);
	lv_obj_set_style(gui.status, &hint_small_style);
	lv_label_set_static_text(gui.status, "Tap an entry to move or delete it.");
	lv_obj_set_pos(gui.status, 4, 538);

	if (!sd_mount())
	{
		_reload();
		sd_unmount();
	}
	if (!set)
		lv_label_set_static_text(gui.status, SYMBOL_WARNING"  The boot entries can't be read.");

	_refresh_lists();
}
