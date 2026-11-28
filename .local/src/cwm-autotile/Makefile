CC ?= cc
CFLAGS ?= -O2
CFLAGS += -Wall -Wextra
CPPFLAGS += -I/usr/X11R6/include
LDFLAGS += -L/usr/X11R6/lib

all: cwm-autotile

cwm-autotile: cwm-autotile.c
	${CC} ${CPPFLAGS} ${CFLAGS} ${LDFLAGS} -o $@ cwm-autotile.c -lXrandr -lX11-xcb -lX11 -lxcb-randr -lxcb

clean:
	rm -f cwm-autotile

.PHONY: all clean
