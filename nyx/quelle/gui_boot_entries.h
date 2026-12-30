/*
 * Boot entry manager for Nyx.
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms and conditions of the GNU General Public License,
 * version 2, as published by the Free Software Foundation.
 */

#ifndef _GUI_BOOT_ENTRIES_H_
#define _GUI_BOOT_ENTRIES_H_

#include <libs/lvgl/lvgl.h>

// Opens the window. The callback runs with NULL after it was closed.
void create_win_boot_entries(lv_action_t closed);

#endif
