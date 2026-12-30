#pragma once
#include <utils/types.h>

enum { FONT_TITLE, FONT_NUMBER, FONT_TEXT, FONT_SMALL };
enum { SPRITE_BUTTON, SPRITE_FRAME, SPRITE_DISC };
enum { COLOR_BACK, COLOR_TEXT, COLOR_SOFT, COLOR_ACCENT, COLOR_TRACK, COLOR_ON_ACCENT };
enum { ALIGN_LEFT, ALIGN_CENTER, ALIGN_RIGHT };

bool ui_init(u32 *framebuffer, u8 *assets, u32 size);
void ui_clear();
void ui_box(int x, int y, int width, int height, u32 color);
void ui_sprite(int x, int y, u32 sprite, u32 color, u32 back);
int  ui_text_width(u32 font, const char *text);
void ui_text(int x, int y, u32 font, u32 color, u32 back, u32 align, const char *text);
void ui_logo(u32 percent);
void ui_due();            // The panel has finished a picture.
void ui_paint(u32 limit); // Moves the logo on, stops after about limit microseconds.
