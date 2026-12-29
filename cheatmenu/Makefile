.SUFFIXES:
ifeq ($(strip $(DEVKITPRO)),)
$(error DEVKITPRO fehlt)
endif
TOPDIR ?= $(CURDIR)
include $(DEVKITPRO)/libnx/switch_rules

APP_TITLE	:= Vela Cheats
APP_AUTHOR	:= Vela
APP_VERSION	?= 1.0.0
TARGET		:= Vela-Cheats
BUILD		:= build
SOURCES		:= source
INCLUDES	:= source
NO_ICON		:= 1
include $(TOPDIR)/libultrahand/ultrahand.mk

ARCH	:= -march=armv8-a+simd+crc+crypto -mtune=cortex-a57 -mtp=soft -fPIE
CFLAGS	:= -Wall -O2 -ffunction-sections -fdata-sections -flto -fuse-linker-plugin -fomit-frame-pointer \
	   -fno-strict-aliasing $(ARCH) $(DEFINES) $(INCLUDE) -D__SWITCH__ -D__OVERLAY__ -DAPP_VERSION="\"$(APP_VERSION)\"" \
	   -DUI_OVERRIDE_PATH="\"/config/vela-cheats/\"" -DUSE_EXCEPTION_WRAP=1
CXXFLAGS := $(CFLAGS) -std=c++23 -Wno-dangling-else -fno-exceptions -fno-rtti -fno-unwind-tables -fno-asynchronous-unwind-tables
ASFLAGS	:= $(ARCH)
LDFLAGS	:= -specs=$(DEVKITPRO)/libnx/switch.specs $(ARCH) -Wl,-Map,$(notdir $*.map) -Wl,--as-needed -Wl,--gc-sections \
	   -Wl,-wrap,__cxa_throw -Wl,-wrap,_Unwind_Resume -Wl,-wrap,__gxx_personality_v0
LIBS	:= -lcurl -lz -lminizip -lmbedtls -lmbedx509 -lmbedcrypto -lnx
LIBDIRS	:= $(PORTLIBS) $(LIBNX)

ifneq ($(BUILD),$(notdir $(CURDIR)))
export OUTPUT	:= $(CURDIR)/$(TARGET)
export TOPDIR	:= $(CURDIR)
export VPATH	:= $(foreach dir,$(SOURCES),$(CURDIR)/$(dir))
export DEPSDIR	:= $(CURDIR)/$(BUILD)
CFILES		:= $(foreach dir,$(SOURCES),$(notdir $(wildcard $(dir)/*.c)))
CPPFILES	:= $(foreach dir,$(SOURCES),$(notdir $(wildcard $(dir)/*.cpp)))
export LD	:= $(CXX)
export OFILES	:= $(CPPFILES:.cpp=.o) $(CFILES:.c=.o)
export INCLUDE	:= $(foreach dir,$(INCLUDES),-I$(CURDIR)/$(dir)) $(foreach dir,$(LIBDIRS),-I$(dir)/include) -I$(CURDIR)/$(BUILD)
export LIBPATHS	:= $(foreach dir,$(LIBDIRS),-L$(dir)/lib)
export NROFLAGS	+= --nacp=$(OUTPUT).nacp
.PHONY: $(BUILD) all clean
all: $(BUILD)
$(BUILD):
	@mkdir -p $@
	@$(MAKE) --no-print-directory -C $(BUILD) -f $(CURDIR)/Makefile
clean:
	@rm -rf $(BUILD) $(TARGET).*
else
all: $(OUTPUT).ovl
# Am Kennzeichen am Ende erkennt Ultrahand ein passendes Overlay.
$(OUTPUT).ovl: $(OUTPUT).elf $(OUTPUT).nacp
	@elf2nro $< $@ $(NROFLAGS)
	@printf 'ULTR' >> $@
$(OUTPUT).elf: $(OFILES)
-include $(OFILES:.o=.d)
endif
