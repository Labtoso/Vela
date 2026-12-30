// Lässt den Installer am Rechner laufen: echtes FatFs auf einem Kartenabbild, Tasten und Bildschirm nachgebaut.
// Aufruf: test <abbild> <befehl> [argumente]
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <input/joycon.h>
#include <input/touch.h>
#include <libs/fatfs/ff.h>
#include <libs/fatfs/diskio.h>

#include <storage/sdmmc.h>

#include "installer.h"
#include "paket.h"
#include "oberflaeche.h"
#include "takt.h"

void gfx_printf(const char *text, ...) { puts(text); }
sdmmc_storage_t sd_storage;

static FILE *image;
static u32 sectors, framebuffer[1280 * 720], now;
static void take_shot();
static long writes_left = -1; // Strom weg nach so vielen Sektoren.
static const char *keys = "", *shots;
static int shot;

DSTATUS disk_status(BYTE d) { return 0; }
DSTATUS disk_initialize(BYTE d) { return 0; }
DRESULT disk_read(BYTE d, BYTE *b, DWORD s, UINT n)
{
	fseek(image, (long)s * 512, SEEK_SET);
	return fread(b, 512, n, image) == n ? RES_OK : RES_ERROR;
}
DRESULT disk_write(BYTE d, const BYTE *b, DWORD s, UINT n)
{
	fseek(image, (long)s * 512, SEEK_SET);
	for (UINT i = 0; i < n; i++, b += 512)
	{
		if (!writes_left)
		{
			fflush(image);
			take_shot();
			_exit(9);
		}
		if (writes_left > 0)
			writes_left--;
		fwrite(b, 512, 1, image);
	}
	return RES_OK;
}
DRESULT disk_ioctl(BYTE d, BYTE c, void *b)
{
	if (c == GET_SECTOR_COUNT) *(DWORD *)b = sectors;
	if (c == GET_BLOCK_SIZE) *(DWORD *)b = 32768;
	return RES_OK;
}
void *ff_memalloc(UINT n) { return malloc(n); }
void ff_memfree(void *p) { free(p); }

u32 get_tmr_ms() { return now; }
u32 get_tmr_us() { return now * 1000; }

// Statt der Unterbrechung: Mit jedem Schritt der Arbeit ist ein Bild fällig, gezeichnet wird in Stücken.
static bool running, held;
static u32 beats;
void takt_start() { running = true; }
void takt_stop() { running = false; }
void takt_hold(bool hold) { held = hold; }
void takt_work()
{
	if (!running || held) return;
	if (beats++ % 3 == 0) ui_due();
	ui_paint(0);
}
void takt_wait(u32 ms) { while (ms--) { now++; for (int i = 0; i < 40; i++) takt_work(); } }
void jc_init_hw() {}
void jc_deinit() {}
int touch_power_on() { return 1; }
void touch_power_off() {}
void touch_poll(touch_event *e) { e->touch = false; }

static void take_shot()
{
	char name[300];
	if (!shots) return;
	snprintf(name, sizeof(name), "%s-%02d.raw", shots, shot++);
	FILE *f = fopen(name, "wb");
	fwrite(framebuffer, 1, sizeof(framebuffer), f);
	fclose(f);
}

// Jede zweite Abfrage ist nichts gedrückt. '-' wartet, bis die Zeit abläuft.
jc_gamepad_rpt_t *joycon_poll()
{
	static jc_gamepad_rpt_t pad;
	static int step;
	memset(&pad, 0, sizeof(pad));
	if (step++ % 2 == 0 || *keys == '-') return &pad;
	take_shot();
	if (!*keys) { puts("Taste fehlt"); exit(3); }
	pad.a = *keys == 'a';
	pad.b = *keys == 'b';
	keys++;
	return &pad;
}
u8 btn_read() { return 0; }
static void show() {}
static void hide() { take_shot(); }

static void list(char *path)
{
	DIR dir;
	FILINFO info;
	u32 length = strlen(path);
	f_opendir(&dir, path);
	while (f_readdir(&dir, &info) == FR_OK && info.fname[0])
	{
		sprintf(path + length, "%s%s", length ? "/" : "", info.fname);
		if (info.fattrib & AM_DIR)
			list(path);
		else
		{
			u32 size, sum = 0;
			u8 *data = file_load(path, &size);
			for (u32 i = 0; data && i < size; i++)
				sum = sum * 31 + data[i];
			printf("%s\t%u\t%08x\n", path, size, sum);
			free(data);
		}
		path[length] = 0;
	}
	f_closedir(&dir);
}

int main(int argc, char **argv)
{
	static FATFS fs;
	image = fopen(argv[1], "r+b");
	fseek(image, 0, SEEK_END);
	sectors = ftell(image) / 512;
	const char *command = argv[2];

	if (f_mount(&fs, "sd:", 1) != FR_OK) { puts("mount"); return 4; }
	if (!strcmp(command, "run"))
	{
		keys = argv[3];
		if (argc > 4) writes_left = atol(argv[4]);
		if (argc > 5) shots = argv[5];
		installer_run(framebuffer, show, hide);
		installer_stop();
	}
	else if (!strcmp(command, "list"))
	{
		char path[1024] = "";
		list(path);
	}
	else // put: Liste aus "quelle\tziel"
	{
		char line[1024];
		while (fgets(line, sizeof(line), stdin))
		{
			char *to = strchr(line, '\t');
			*to++ = 0;
			to[strcspn(to, "\n")] = 0;
			for (char *s = strchr(to, '/'); s; s = strchr(s + 1, '/')) { *s = 0; f_mkdir(to); *s = '/'; }
			FILE *f = fopen(line, "rb");
			fseek(f, 0, SEEK_END);
			long n = ftell(f);
			rewind(f);
			char *data = malloc(n + 1);
			fread(data, 1, n, f);
			fclose(f);
			FIL out; UINT w = 0;
			if (f_open(&out, to, FA_WRITE | FA_CREATE_ALWAYS) || f_write(&out, data, n, &w) || w != n || f_close(&out)) { printf("put %s\n", to); return 5; }
			free(data);
		}
	}
	f_mount(NULL, "sd:", 0);
	fclose(image);
	return 0;
}
