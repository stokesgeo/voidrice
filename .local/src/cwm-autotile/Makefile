# cwm-autotile: built with base make and cc. `make` leaves the program in
# this directory, where the session (.config/x11/xinitrc) looks for it; the
# session runs make by itself on first use and again whenever cwm-autotile.c
# is newer.

PROG=	cwm-autotile
NOMAN=	noman
CFLAGS+=-Wall -Wextra
CPPFLAGS+=-I/usr/X11R6/include
LDADD=	-L/usr/X11R6/lib -lXrandr -lX11-xcb -lX11 -lxcb-randr -lxcb

.include <bsd.prog.mk>
