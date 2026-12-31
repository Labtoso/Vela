#pragma once
#include <utils/types.h>

typedef struct
{
	const u8 *data;
	const u8 *directory;
	u32 size;
	u32 count;
	u32 total; // Bytes after unpacking.
} package_t;

typedef struct
{
	char name[256];
	const u8 *data;
	u32 method, crc, packed, size;
} entry_t;

typedef enum { INSTALL_OK, INSTALL_DAMAGED, INSTALL_WRITE } install_result_t;

typedef void (*progress_t)(u32 percent, const char *path);

extern void (*package_work)(); // Called again and again while something takes long.

bool package_open(package_t *package, const u8 *data, u32 size);
bool package_find(const package_t *package, const char *name, entry_t *entry);
u8  *package_extract(const entry_t *entry, u8 *buffer, u32 capacity);
install_result_t package_install(const package_t *package, progress_t progress, char *failed);

bool file_exists(const char *path);
u8  *file_load(const char *path, u32 *size);
bool file_store(const char *path, const void *data, u32 size);
bool ini_get(const char *text, const char *section, const char *key, char *value, u32 capacity);
bool ini_set_file(const char *path, const char *section, const char *key, const char *value);
void restore_settings();
void rename_repair();
void menu_remove(const char *title);

// Vela and Stock, see modus.c.
#define STOCK_ON "config/vela/modus/stock"    // There while Stock is in use.
#define TO_STOCK "config/vela/modus/zu_stock" // Ultrahand asks for the change with these.
#define TO_VELA  "config/vela/modus/zu_vela"
const char *card_path(const char *path);
bool mode_open(const package_t *package);
bool mode_set_aside();
bool mode_provide();
bool mode_switch(bool stock, progress_t progress, char *failed);

#define THEMES        "config/vela/themes/"
#define HEKATE_THEMES "config/vela/hekate/"
bool theme_folder(const char *key, const char *place, char *folder);
