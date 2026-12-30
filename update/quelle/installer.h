#pragma once
#include <utils/types.h>

void installer_run(u32 *framebuffer, void (*show)(), void (*hide)());
void installer_stop();
