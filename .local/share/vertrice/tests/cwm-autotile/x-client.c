/* Test X server fixture: persistent, positioned clients with ICCCM/EWMH hints. */
#include <err.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include <X11/Xatom.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>

int
main(int argc, char **argv)
{
	Display *dpy;
	Window w;
	XClassHint class;
	XSizeHints hints = { 0 };
	Atom type;
	int y = 100, height = 90;

	if (argc < 2 || argc > 3)
		errx(1, "usage: %s name [transient-parent]", argv[0]);
	if ((dpy = XOpenDisplay(NULL)) == NULL)
		errx(1, "cannot open DISPLAY");
	if (!strcmp(argv[1], "vbar")) {
		y = 746;
		height = 22;
	}
	w = XCreateSimpleWindow(dpy, DefaultRootWindow(dpy), 100, y, 220,
	    height, 0, 0, 0);
	class.res_name = argv[1];
	class.res_class = "XTerm";
	XSetClassHint(dpy, w, &class);
	XStoreName(dpy, w, argv[1]);
	hints.flags = USPosition | USSize;
	XSetWMNormalHints(dpy, w, &hints);
	if (argc == 3)
		XSetTransientForHint(dpy, w, strtoul(argv[2], NULL, 0));
	if (!strcmp(argv[1], "dialog") || !strcmp(argv[1], "utility")) {
		type = XInternAtom(dpy, !strcmp(argv[1], "dialog") ?
		    "_NET_WM_WINDOW_TYPE_DIALOG" : "_NET_WM_WINDOW_TYPE_UTILITY",
		    False);
		XChangeProperty(dpy, w, XInternAtom(dpy, "_NET_WM_WINDOW_TYPE", False),
		    XA_ATOM, 32, PropModeReplace, (unsigned char *)&type, 1);
	}
	XMapWindow(dpy, w);
	XFlush(dpy);
	printf("0x%lx\n", w);
	fflush(stdout);
	for (;;)
		pause();
}
