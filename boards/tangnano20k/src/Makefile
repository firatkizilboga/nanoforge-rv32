# SPDX-License-Identifier: Apache-2.0
include $(TOPDIR)/Make.defs
CSRCS = litex_boot.c nano_initialize.c
ifeq ($(CONFIG_NANO_GUI),y)
CSRCS += nano_fb.c
endif
ifeq ($(CONFIG_BOARDCTL_RESET),y)
CSRCS += litex_reset.c
endif
include $(TOPDIR)/boards/Board.mk
