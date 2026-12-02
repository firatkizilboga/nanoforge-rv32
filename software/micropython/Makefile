# SPDX-License-Identifier: MIT
# Uses the NuttX exported build flags, startup object and userspace libraries.
.DEFAULT_GOAL := all
include $(TOPDIR)/Make.defs

PROJECT := $(abspath $(dir $(lastword $(filter %/micropython/Makefile,$(MAKEFILE_LIST)))))
SOURCES := $(wildcard $(EMBED_DIR)/py/*.c) \
           $(EMBED_DIR)/shared/runtime/gchelper_generic.c \
           $(PROJECT)/main.c
OBJECTS := $(addprefix $(OUTPUT)/obj/,$(notdir $(SOURCES:.c=.o)))
VPATH := $(sort $(dir $(SOURCES)))
# MicroPython deliberately tests undefined optional feature macros with #if.
CFLAGS += -Wno-undef -std=gnu99 -DNDEBUG -I$(PROJECT) -I$(EMBED_DIR) -I$(EMBED_DIR)/port

.PHONY: all
all: $(OUTPUT)/micropython

$(OUTPUT)/obj/%.o: %.c $(PROJECT)/mpconfigport.h
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -MMD -MP -c $< -o $@

$(OUTPUT)/micropython: $(OBJECTS) $(TOPDIR)/.config $(TOPDIR)/scripts/gnu-elf.ld
	$(LD) $(LDELFFLAGS) --defsym nx_stacksize=32768 -Map=$(OUTPUT)/micropython.map \
	  $(LDLIBPATH) $(ARCHCRT0OBJ) $(OBJECTS) $(LDSTARTGROUP) $(LDLIBS) $(LDENDGROUP) -o $@
	$(STRIP) -K nx_stacksize $@
	chmod +x $@

-include $(OBJECTS:.o=.d)
