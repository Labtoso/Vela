// Draws the installer. Fonts, shapes, colors and the logo come from config/vela/installer.bin (design.py).
#include "oberflaeche.h"

#include <string.h>

#define WIDTH  1280
#define HEIGHT 720

typedef struct __attribute__((packed))
{
	char magic[4];
	u32 colors[6];
	u16 logo_x, logo_y, logo_width, logo_height;
	u32 logo;    // 32 bit pixels
	u32 order;   // 8 bit, percent from which a pixel is lit
	u32 fonts[4];
	u32 sprites[3];
} header_t;

typedef struct __attribute__((packed)) { u16 code, width, height, advance; s16 left, top; u32 pixels; } glyph_t;
typedef struct __attribute__((packed)) { u16 width, height; } sprite_t;

static u32 *_fb;
static const u8 *_assets;
static const header_t *_header;

// The panel is mounted upright, so the picture is turned by 90 degrees.
static inline void _pixel(int x, int y, u32 color)
{
	if ((u32)x < WIDTH && (u32)y < HEIGHT)
		_fb[(WIDTH - 1 - x) * HEIGHT + y] = color;
}

static inline u32 _mix(u32 back, u32 front, u32 alpha)
{
	alpha += alpha >> 7;
	u32 rb = ((back & 0xFF00FF) * (256 - alpha) + (front & 0xFF00FF) * alpha) >> 8 & 0xFF00FF;
	u32 g  = ((back & 0x00FF00) * (256 - alpha) + (front & 0x00FF00) * alpha) >> 8 & 0x00FF00;
	return 0xFF000000 | rb | g;
}

bool ui_init(u32 *framebuffer, const u8 *assets, u32 size)
{
	_fb = framebuffer;
	_assets = assets;
	_header = (const header_t *)assets;
	return assets && size > sizeof(header_t) && !memcmp(_header->magic, "VUI1", 4);
}

void ui_box(int x, int y, int width, int height, u32 color)
{
	for (int i = x; i < x + width; i++)
		for (int j = y; j < y + height; j++)
			_pixel(i, j, _header->colors[color]);
}

void ui_clear()
{
	ui_box(0, 0, WIDTH, HEIGHT, COLOR_BACK);
}

static void _shape(int x, int y, int width, int height, const u8 *alpha, u32 color, u32 back)
{
	for (int j = 0; j < height; j++)
		for (int i = 0; i < width; i++, alpha++)
			if (*alpha)
				_pixel(x + i, y + j, _mix(_header->colors[back], _header->colors[color], *alpha));
}

void ui_sprite(int x, int y, u32 sprite, u32 color, u32 back)
{
	const sprite_t *info = (const sprite_t *)(_assets + _header->sprites[sprite]);
	_shape(x, y, info->width, info->height, (const u8 *)(info + 1), color, back);
}

// Text is UTF-8 with at most two bytes per letter.
static const glyph_t *_glyph(u32 font, const char **text)
{
	const u8 *table = _assets + _header->fonts[font];
	u32 count = table[0] | table[1] << 8, code = (u8)*(*text)++;
	if ((code & 0xE0) == 0xC0 && **text)
		code = (code & 0x1F) << 6 | (*(*text)++ & 0x3F);

	const glyph_t *glyph = (const glyph_t *)(table + 4);
	for (u32 i = 0; i < count; i++)
		if (glyph[i].code == code)
			return &glyph[i];
	return glyph;
}

int ui_text_width(u32 font, const char *text)
{
	int width = 0;
	while (*text)
		width += _glyph(font, &text)->advance;
	return width;
}

// y is the baseline.
void ui_text(int x, int y, u32 font, u32 color, u32 back, u32 align, const char *text)
{
	if (align != ALIGN_LEFT)
		x -= ui_text_width(font, text) / (align == ALIGN_CENTER ? 2 : 1);
	while (*text)
	{
		const glyph_t *glyph = _glyph(font, &text);
		_shape(x + glyph->left, y + glyph->top, glyph->width, glyph->height, _assets + glyph->pixels, color, back);
		x += glyph->advance;
	}
}

// The galaxy lights up from the core to its arms.
void ui_logo(u32 percent)
{
	const u32 *pixel = (const u32 *)(_assets + _header->logo);
	const u8 *order = _assets + _header->order;
	u32 back = _header->colors[COLOR_BACK];

	for (u32 j = 0; j < _header->logo_height; j++)
		for (u32 i = 0; i < _header->logo_width; i++, pixel++, order++)
			if (*order != 0xFF)
				_pixel(_header->logo_x + i, _header->logo_y + j, *order <= percent ? *pixel : _mix(back, *pixel, 120));
}
