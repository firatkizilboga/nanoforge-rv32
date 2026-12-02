# SPDX-License-Identifier: MIT
include $(APPDIR)/Make.defs
PROGNAME = desktop
PRIORITY = 100
STACKSIZE = 8192
MODULE = $(CONFIG_CHIP_DESKTOP)
MAINSRC = desktop_main.c
CSRCS = input_protocol.c input_trace.c ui_worker.c
CXXSRCS = ui_mouse.cxx
CFLAGS += -I$(APPDIR)/graphics/nxglyphs/include
include $(APPDIR)/Application.mk
