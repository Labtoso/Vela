// Moves the logo with every picture of the panel, also while files are being copied.
//
// A timer interrupts the work a thousand times per second and looks whether the panel has finished a picture.
// If so, the next one of the logo is drawn in short pieces, so nothing else ever has to wait for long.
#include "takt.h"

#include <display/di.h>
#include <soc/bpmp.h>
#include <soc/irq.h>
#include <soc/t210.h>
#include <utils/util.h>

#include "oberflaeche.h"

#define TMR2_PTV 0x08
#define TMR2_PCR 0x0C

#define BEAT     1000  // Microseconds.
#define PIECE    500
#define PICTURE  16667

extern void irq_enable_cpu_irq_exceptions();
extern void irq_disable_cpu_irq_exceptions();
extern void __real_bpmp_mmu_maintenance(u32 op, bool force);

static volatile bool _running, _held;
static volatile u32 _beats; // Time of the last interrupt.
static u32 _picture, _storm;

// Set by exception_handlers.S when the program crashed and has started again.
#define CRASHED (*(volatile u32 *)0x4003FFFC == 0x30505645)

static void _go_on()
{
	u32 now = get_tmr_us();
	if (DISPLAY_A(_DIREG(DC_CMD_INT_STATUS)) & DC_CMD_INT_FRAME_END_INT)
	{
		DISPLAY_A(_DIREG(DC_CMD_INT_STATUS)) = DC_CMD_INT_FRAME_END_INT;
		_picture = now;
		ui_due();
	}
	else if (now - _picture > PICTURE + 2 * BEAT) // The panel does not tell, then the clock has to do.
	{
		_picture += PICTURE;
		if (now - _picture > 3 * PICTURE)
			_picture = now;
		ui_due();
	}
	ui_paint(PIECE);
}

static int _beat(u32 irq, void *data)
{
	return IRQ_HANDLED;
}

// Takes the place of the handler in irq.c, there is only this one source.
void __wrap_irq_handler()
{
	u32 now = get_tmr_us();
	TMR(TMR2_PCR) = TIMER_INTR_CLR;
	(void)TMR(TMR2_PCR);

	// Something else calls all the time. The work matters more than the logo.
	if (now - _beats < BEAT / 10)
	{
		if (++_storm > 20)
			for (u32 i = 0; i < 6; i++)
				ICTLR(i, PRI_ICTLR_COP_IER_CLR) = ~0u;
		return;
	}
	_storm = 0;
	_beats = now;
	if (_running && !_held)
		_go_on();
}

void takt_start()
{
	if (_running)
		return;
	_picture = _beats = get_tmr_us();
	_held = false;
	DISPLAY_A(_DIREG(DC_CMD_INT_ENABLE)) = DC_CMD_INT_FRAME_END_INT;
	DISPLAY_A(_DIREG(DC_CMD_INT_STATUS)) = DC_CMD_INT_FRAME_END_INT;

	_running = true;
	if (CRASHED) // Then without interrupts, see takt_work.
		return;
	TMR(TMR2_PCR) = TIMER_INTR_CLR;
	irq_request(IRQ_TMR2, _beat, NULL, IRQ_FLAG_NONE);
	TMR(TMR2_PTV) = TIMER_EN | TIMER_PER_EN | (BEAT - 1);
}

void takt_stop()
{
	if (!_running)
		return;
	TMR(TMR2_PTV) = 0;
	irq_free(IRQ_TMR2);
	TMR(TMR2_PCR) = TIMER_INTR_CLR;
	DISPLAY_A(_DIREG(DC_CMD_INT_ENABLE)) = 0;
	_running = false;
}

// The Joy-Con send faster than their buffer could wait for a piece of the logo.
void takt_hold(bool hold)
{
	_held = hold;
}

// In case the interrupts do not arrive, the logo at least moves on between two steps of the work.
void takt_work()
{
	if (_running && !_held && get_tmr_us() - _beats > 50000)
		_go_on();
}

// Sleeping would also stop the interrupts.
void takt_wait(u32 ms)
{
	u32 start = get_tmr_us();
	while (get_tmr_us() - start < ms * 1000)
		takt_work();
}

// Nothing may use the memory while the cache is written back and emptied.
void __wrap_bpmp_mmu_maintenance(u32 op, bool force)
{
	if (_running)
		irq_disable_cpu_irq_exceptions();
	__real_bpmp_mmu_maintenance(op, force);
	if (_running)
		irq_enable_cpu_irq_exceptions();
}
