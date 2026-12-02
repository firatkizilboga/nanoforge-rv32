# SPDX-License-Identifier: MIT
include $(APPDIR)/Make.defs
PROGNAME = micropython
PRIORITY = 100
STACKSIZE = 32768
MODULE = $(CONFIG_CHIP_MICROPYTHON)
MAINSRC = micropython_main.c
CSRCS = $(notdir $(wildcard embed/py/*.c)) gchelper_generic.c
VPATH = embed/py:embed/shared/runtime
CFLAGS += -Wno-undef -std=gnu99 -DNDEBUG -DFPGA_PY_BUILTIN=1
CFLAGS += -I$(CURDIR) -I$(CURDIR)/embed -I$(CURDIR)/embed/port
include $(APPDIR)/Application.mk
