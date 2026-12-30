/*
 * Startet die originale Firmware vom internen Speicher.
 *
 * Macht dasselbe wie Reboot, OFW in hekate: Die Konsole wird vollständig neu gestartet und der
 * Bootloader von Nintendo übernimmt. Von der SD-Karte wird danach nichts gelesen. Ein Eintrag mit
 * stock=1 reicht dafür nicht, auf Mariko und OLED lädt hekate damit trotzdem exosphere.
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms and conditions of the GNU General Public License,
 * version 2, as published by the Free Software Foundation.
 */

#include <soc/pmc.h>
#include <soc/t210.h>
#include <soc/timer.h>

// Liegt am Anfang der Datei, braucht keinen Stapel und läuft an jeder Adresse.
__attribute__((section(".text._start"), noreturn)) void _start(void)
{
	// Der Bootloader von Nintendo brennt bei diesem Start keine Sicherungen.
	PMC(APBDEV_PMC_SCRATCH200) = PMC_NX_PANIC_BYPASS_FUSES;

	// Wie watchdog_start(0, TIMER_PMCRESET_EN) in hekate: sofortiger Neustart.
	TMR(TIMER_WDT4_UNLOCK_PATTERN) = TIMER_MAGIC_PTRN;
	TMR(TIMER_TMR9_TMR_PTV) = TIMER_EN | TIMER_PER_EN;
	TMR(TIMER_WDT4_CONFIG)  = TIMER_SRC(9) | TIMER_PER(1) | TIMER_PMCRESET_EN;
	TMR(TIMER_WDT4_COMMAND) = TIMER_START_CNT;

	while (1)
		;
}
