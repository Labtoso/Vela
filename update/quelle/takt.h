#pragma once
#include <utils/types.h>

void takt_start();
void takt_stop();
void takt_hold(bool hold); // While it is held the logo stands still.
void takt_work();          // Has to be called now and then during long work.
void takt_wait(u32 ms);
