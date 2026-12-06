#include <sys/param.h>

#include <err.h>
#include <limits.h>
#include <signal.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include <X11/Xatom.h>
#include <X11/Xlib.h>
#include <X11/Xlib-xcb.h>
#include <X11/Xutil.h>
#include <X11/extensions/Xrandr.h>
#include <xcb/randr.h>

#define MAXCLIENTS 128
#define CWM_GROUPS 10

static const char *const names[] = {
	"_NET_SUPPORTING_WM_CHECK", "_NET_SUPPORTED", "_NET_CLIENT_LIST",
	"_NET_CURRENT_DESKTOP", "_NET_WORKAREA", "_NET_WM_DESKTOP",
	"_NET_WM_WINDOW_TYPE", "_NET_WM_WINDOW_TYPE_NORMAL", "_NET_WM_STATE",
	"_NET_WM_STATE_DEMANDS_ATTENTION", "_CWM_WM_STATE_FREEZE",
	"_NET_WM_STATE_FULLSCREEN", "_NET_WM_STATE_MAXIMIZED_HORZ",
	"_NET_WM_STATE_MAXIMIZED_VERT"
};
enum {
	CHECK, SUPPORTED, LIST, CURRENT, WORK, DESKTOP, TYPE, NORMAL, STATE,
	ATTENTION, FREEZE, FULL, MAXH, MAXV
};
static Atom a[nitems(names)];
static Display *dpy;
static Window root, wm, watcher;
static Atom selection, stop;
static int rw, rh, rr;
static unsigned long age[MAXCLIENTS], last[MAXCLIENTS];
static int nage, nlast;
static unsigned long lastgroup;

static int (*old_error)(Display *, XErrorEvent *);

static int
xerror(Display *d, XErrorEvent *e)
{
	/* A client can disappear between observation and an X request. */
	if (e->error_code == BadWindow)
		return 0;
	return old_error(d, e);
}

/* A missing property is empty; malformed or truncated data is not. */
static int
prop(Window w, Atom key, Atom type, unsigned long *out, int max)
{
	Atom actual;
	int format, result;
	unsigned long n, extra;
	unsigned char *data = NULL;

	result = XGetWindowProperty(dpy, w, key, 0, max, False, type,
	    &actual, &format, &n, &extra, &data);
	if (result != Success || extra || (actual != None &&
	    (actual != type || format != 32 || n > (unsigned long)max))) {
		if (data != NULL)
			XFree(data);
		return -1;
	}
	if (n != 0)
		memcpy(out, data, n * sizeof(*out));
	if (data != NULL)
		XFree(data);
	return n;
}

static int
has(const unsigned long *v, int n, unsigned long id)
{
	int i;

	for (i = 0; i < n; i++)
		if (v[i] == id)
			return 1;
	return 0;
}

struct topology {
	Time config;
	RRCrtc crtc;
	RRMode mode;
	RROutput output;
	Atom monitor;
};

static void
check_transform(RRCrtc crtc)
{
	static const xcb_render_transform_t identity = {
		.matrix11 = 1 << 16, .matrix22 = 1 << 16, .matrix33 = 1 << 16
	};
	xcb_connection_t *conn = XGetXCBConnection(dpy);
	xcb_randr_get_crtc_transform_reply_t *reply;

	/*
	 * libXrandr can substitute identity when the request fails. Use a
	 * checked reply on the same connection; Xlib still owns the events.
	 * Xvfb reports identity even without support for setting transforms.
	 */
	reply = xcb_randr_get_crtc_transform_reply(conn,
	    xcb_randr_get_crtc_transform(conn, crtc), NULL);
	if (reply == NULL || reply->length < 16)
		errx(1, "cannot read active RandR transform");
	if (memcmp(&reply->current_transform, &identity, sizeof(identity)) != 0)
		errx(1, "requires an identity active RandR transform");
	free(reply);
}

static struct topology
topology(void)
{
	struct topology t = { 0 };
	XWindowAttributes wa;
	XRRScreenResources *res;
	XRRCrtcInfo *c;
	XRRMonitorInfo *m;
	int i, n, active = 0;

	if (!XGetWindowAttributes(dpy, root, &wa) || wa.width != rw ||
	    wa.height != rh || rw > SHRT_MAX || rh > SHRT_MAX)
		errx(1, "unsupported root geometry");
	res = XRRGetScreenResourcesCurrent(dpy, root);
	if (res == NULL)
		errx(1, "cannot read RandR resources");
	t.config = res->configTimestamp;
	for (i = 0; i < res->ncrtc; i++) {
		c = XRRGetCrtcInfo(dpy, res, res->crtcs[i]);
		if (c == NULL)
			errx(1, "cannot read RandR CRTC");
		if (c->mode != None) {
			if (++active != 1 || c->noutput != 1 || c->x || c->y ||
			    (int)c->width != rw || (int)c->height != rh ||
			    c->rotation != RR_Rotate_0)
				errx(1, "requires one unrotated output covering the root");
			t.crtc = res->crtcs[i];
			check_transform(t.crtc);
			t.mode = c->mode;
			t.output = c->outputs[0];
		}
		XRRFreeCrtcInfo(c);
	}
	XRRFreeScreenResources(res);
	m = XRRGetMonitors(dpy, root, True, &n);
	if (active != 1 || m == NULL || n != 1 || m->noutput != 1 ||
	    m->outputs[0] != t.output || m->x || m->y || m->width != rw ||
	    m->height != rh)
		errx(1, "requires one active RandR monitor covering the root");
	t.monitor = m->name;
	XRRFreeMonitors(m);
	return t;
}

static int
reserved(Window w)
{
	XClassHint hint;
	int skip = 0;

	if (XGetClassHint(dpy, w, &hint)) {
		skip = !strcmp(hint.res_name, "vbar") ||
		    !strcmp(hint.res_name, "spterm") ||
		    !strcmp(hint.res_name, "spcalc") ||
		    !strcmp(hint.res_name, "spclaude");
		XFree(hint.res_name);
		XFree(hint.res_class);
	}
	return skip;
}

/* -1 means do not lay out this snapshot, even if other clients qualify. */
static int
candidate(Window w, unsigned long group, int *border)
{
	XWindowAttributes wa;
	unsigned long desktop, v[32];
	Window transient;
	int i, n;

	if (!XGetWindowAttributes(dpy, w, &wa) || wa.map_state != IsViewable ||
	    wa.override_redirect || wa.class != InputOutput)
		return 0;
	if (prop(w, a[DESKTOP], XA_CARDINAL, &desktop, 1) != 1)
		return -1;
	if ((uint32_t)desktop == UINT32_MAX)
		return 0;
	if (desktop != group)
		return -1;
	if (reserved(w) || XGetTransientForHint(dpy, w, &transient))
		return 0;
	n = prop(w, a[TYPE], XA_ATOM, v, nitems(v));
	if (n != 0 && (n != 1 || v[0] != a[NORMAL]))
		return 0;
	n = prop(w, a[STATE], XA_ATOM, v, nitems(v));
	if (n < 0 || has(v, n, a[FULL]) || has(v, n, a[MAXH]) ||
	    has(v, n, a[MAXV]) || has(v, n, a[FREEZE]))
		return -1;
	for (i = 0; i < n; i++)
		if (v[i] != a[ATTENTION])
			return 0;
	*border = wa.border_width;
	return 1;
}

struct tile {
	int x, y, w, h;
};

struct plan {
	unsigned long ids[MAXCLIENTS], win[MAXCLIENTS], group, box[4];
	int nids, nwin, border[MAXCLIENTS];
};

static void
layout(const struct plan *p, struct tile *t)
{
	int i, x = p->box[0], y = p->box[1], w = p->box[2], h = p->box[3];
	int left = p->nwin == 1 ? w : w * 55 / 100;
	int top = 0, bottom;

	for (i = 0; i < p->nwin; i++) {
		if (i == 0)
			t[i] = (struct tile){ x, y, left, h };
		else {
			bottom = h * i / (p->nwin - 1);
			t[i] = (struct tile){ x + left, y + top, w - left,
			    bottom - top };
			top = bottom;
		}
		t[i].w -= 2 * p->border[i];
		t[i].h -= 2 * p->border[i];
	}
}

static int
fits(const struct plan *p, const struct tile *t)
{
	XSizeHints hints;
	long supplied;
	int i;

	for (i = 0; i < p->nwin; i++) {
		if (t[i].w < 1 || t[i].h < 1)
			return 0;
		if (XGetWMNormalHints(dpy, p->win[i], &hints, &supplied) &&
		    (((hints.flags & PMinSize) && (t[i].w < hints.min_width ||
		    t[i].h < hints.min_height)) ||
		    ((hints.flags & PMaxSize) && (t[i].w > hints.max_width ||
		    t[i].h > hints.max_height))))
			return 0;
	}
	return 1;
}

static void
read_clients(struct plan *p)
{
	unsigned long check;
	int i;

	if (prop(root, a[CHECK], XA_WINDOW, &check, 1) != 1 || check != wm ||
	    prop(wm, a[CHECK], XA_WINDOW, &check, 1) != 1 || check != wm)
		errx(1, "window manager changed");
	p->nids = prop(root, a[LIST], XA_WINDOW, p->ids, MAXCLIENTS);
	if (p->nids < 0)
		errx(1, "invalid or oversized cwm client list");
	for (i = 0; i < p->nids; i++)
		if (p->ids[i] == None || p->ids[i] == root || p->ids[i] == wm)
			errx(1, "invalid window ID in cwm client list");
}

static void
observe(const struct plan *p)
{
	XWindowAttributes wa;
	Window w;
	int i, kept = 0;

	/* Keep the order already observed, including clients in hidden groups. */
	for (i = 0; i < nage; i++)
		if (has(p->ids, p->nids, age[i]))
			age[kept++] = age[i];
	for (i = 0; i < p->nids; i++) {
		w = p->ids[i];
		/* A listed ID may already be gone or not identify a window. */
		if (!has(age, kept, w) && XGetWindowAttributes(dpy, w, &wa) &&
		    wa.class == InputOutput) {
			age[kept++] = w;
			XSelectInput(dpy, w, PropertyChangeMask);
		}
	}
	nage = kept;
}

static int
sample(struct plan *p)
{
	int i, eligible;

	p->nwin = 0;
	if (prop(root, a[CURRENT], XA_CARDINAL, &p->group, 1) != 1 ||
	    p->group == 0 || p->group >= CWM_GROUPS)
		return 0;
	for (i = 0; i < nage; i++) {
		eligible = candidate(age[i], p->group, &p->border[p->nwin]);
		if (eligible < 0)
			return 0;
		if (eligible == 1)
			p->win[p->nwin++] = age[i];
	}
	return 1;
}

static void
read_box(struct plan *p)
{
	unsigned long work[4 * CWM_GROUPS], *box;

	if (prop(root, a[WORK], XA_CARDINAL, work, nitems(work)) != nitems(work))
		errx(1, "invalid cwm work area");
	box = work + 4 * p->group;
	if (!box[2] || !box[3] || box[0] >= (unsigned long)rw ||
	    box[1] >= (unsigned long)rh || box[2] > rw - box[0] ||
	    box[3] > rh - box[1])
		errx(1, "work area is outside the root");
	memcpy(p->box, box, sizeof(p->box));
}

static int
relevant(XEvent *e)
{
	Atom p;

	if ((e->type == ClientMessage && e->xclient.window == watcher &&
	    e->xclient.message_type == stop && e->xclient.format == 32) ||
	    (e->type == SelectionClear && e->xselectionclear.selection == selection))
		exit(0);
	if (e->type == rr + RRScreenChangeNotify || e->type == rr + RRNotify ||
	    (e->type == ConfigureNotify && e->xconfigure.window == root))
		errx(1, "display changed; restart only on a supported topology");
	if (e->type == DestroyNotify && e->xdestroywindow.window == wm)
		errx(1, "window manager exited");
	if (e->type == MapNotify || e->type == UnmapNotify ||
	    e->type == DestroyNotify)
		return 1;
	if (e->type != PropertyNotify)
		return 0;
	p = e->xproperty.atom;
	if (e->xproperty.window == root)
		return p == a[LIST] || p == a[CURRENT] || p == a[CHECK] ||
		    p == a[WORK];
	return p == a[CHECK] || p == a[DESKTOP] || p == a[TYPE] ||
	    p == a[STATE] || p == XA_WM_TRANSIENT_FOR || p == XA_WM_CLASS ||
	    p == XA_WM_NORMAL_HINTS;
}

static int
drain(void)
{
	XEvent e;
	int update = 0;

	while (XPending(dpy)) {
		XNextEvent(dpy, &e);
		update |= relevant(&e);
	}
	return update;
}

static int
submit(const struct plan *p, const struct tile *t, struct topology before)
{
	struct plan now;
	struct topology after;
	int i, same;

	read_clients(&now);
	same = now.nids == p->nids &&
	    memcmp(now.ids, p->ids, p->nids * sizeof(*p->ids)) == 0 &&
	    sample(&now) && now.group == p->group && now.nwin == p->nwin &&
	    memcmp(now.win, p->win, p->nwin * sizeof(*p->win)) == 0 &&
	    memcmp(now.border, p->border, p->nwin * sizeof(*p->border)) == 0;
	if (same && p->nwin != 0) {
		read_box(&now);
		same = memcmp(now.box, p->box, sizeof(p->box)) == 0 && fits(p, t);
	}
	/* A monitor object can change without a usable notification. */
	after = topology();
	/* Even equal samples can straddle cwm's queued group/state updates. */
	if (drain() || !same || before.config != after.config ||
	    before.crtc != after.crtc || before.mode != after.mode ||
	    before.output != after.output || before.monitor != after.monitor)
		return 0;
	/* cwm handles these asynchronously; neither check nor send is atomic. */
	for (i = 0; i < p->nwin; i++)
		XMoveResizeWindow(dpy, p->win[i], t[i].x, t[i].y, t[i].w, t[i].h);
	XFlush(dpy);
	return 1;
}

/* Return 1 only when a stale proposal needs to be sampled afresh. */
static int
refresh(void)
{
	struct plan p;
	struct tile t[MAXCLIENTS];
	struct topology before;

	read_clients(&p);
	observe(&p);
	/* Focus, excluded clients and hints alone must not undo manual moves. */
	if (!sample(&p) || (p.nwin == nlast && p.group == lastgroup &&
	    memcmp(p.win, last, p.nwin * sizeof(*last)) == 0))
		return 0;
	before = topology();
	if (p.nwin != 0) {
		read_box(&p);
		layout(&p, t);
		if (!fits(&p, t))
			return 0;
	}
	if (!submit(&p, t, before))
		return 1;
	memcpy(last, p.win, p.nwin * sizeof(*last));
	nlast = p.nwin;
	lastgroup = p.group;
	return 0;
}

static void
claim_watcher(void)
{
	Window owner;

	/* Serialize the check and claim across manual and session starts. */
	XGrabServer(dpy);
	owner = XGetSelectionOwner(dpy, selection);
	if (owner == None) {
		watcher = XCreateSimpleWindow(dpy, root, 0, 0, 1, 1, 0, 0, 0);
		XSetSelectionOwner(dpy, selection, watcher, CurrentTime);
		owner = XGetSelectionOwner(dpy, selection);
	}
	XUngrabServer(dpy);
	XFlush(dpy);
	if (watcher == None || owner != watcher)
		errx(1, "another cwm-autotile is already running on %s",
		    DisplayString(dpy));
}

static void
stop_watcher(void)
{
	XEvent e = { 0 };
	Window owner;

	if ((owner = XGetSelectionOwner(dpy, selection)) == None)
		return;
	e.xclient.type = ClientMessage;
	e.xclient.window = owner;
	e.xclient.message_type = stop;
	e.xclient.format = 32;
	if (!XSendEvent(dpy, owner, False, NoEventMask, &e))
		errx(1, "could not send stop request");
	XSync(dpy, False);
}

static int
cwm_ready(void)
{
	unsigned long v[MAXCLIENTS], check, self;
	int n;

	n = prop(root, a[SUPPORTED], XA_ATOM, v, nitems(v));
	if (!has(v, n, a[FREEZE]) ||
	    prop(root, a[CHECK], XA_WINDOW, &check, 1) != 1 ||
	    check == root || check == None ||
	    prop(check, a[CHECK], XA_WINDOW, &self, 1) != 1 || self != check ||
	    prop(root, a[WORK], XA_CARDINAL, v, 4 * CWM_GROUPS) != 4 * CWM_GROUPS)
		return 0;
	wm = check;
	return 1;
}

int
main(int argc, char **argv)
{
	XEvent e;
	int n, error, major, minor, update, wait_cwm, stop_only;

	wait_cwm = argc == 2 && !strcmp(argv[1], "--wait-for-cwm");
	stop_only = argc == 2 && !strcmp(argv[1], "--stop");
	if (argc != 1 && !wait_cwm && !stop_only)
		errx(1, "usage: %s [--wait-for-cwm | --stop]", argv[0]);
	/* A shell may start a background command with SIGINT ignored. */
	if (signal(SIGINT, SIG_DFL) == SIG_ERR)
		err(1, "signal SIGINT");
	if ((dpy = XOpenDisplay(NULL)) == NULL)
		errx(1, "cannot open DISPLAY");
	old_error = XSetErrorHandler(xerror);
	selection = XInternAtom(dpy, "_VERTRICE_CWM_AUTOTILE", False);
	stop = XInternAtom(dpy, "_VERTRICE_CWM_AUTOTILE_STOP", False);
	if (stop_only) {
		stop_watcher();
		return 0;
	}
	if (ScreenCount(dpy) != 1 || !XRRQueryExtension(dpy, &rr, &error) ||
	    !XRRQueryVersion(dpy, &major, &minor) ||
	    major < 1 || (major == 1 && minor < 5))
		errx(1, "requires one X screen and RandR 1.5");
	root = DefaultRootWindow(dpy);
	rw = DisplayWidth(dpy, 0);
	rh = DisplayHeight(dpy, 0);
	claim_watcher();
	XSelectInput(dpy, root, PropertyChangeMask | StructureNotifyMask |
	    SubstructureNotifyMask);
	XRRSelectInput(dpy, root, RRScreenChangeNotifyMask | RRCrtcChangeNotifyMask |
	    RROutputChangeNotifyMask | RRResourceChangeNotifyMask);
	topology();
	for (n = 0; n < (int)nitems(names); n++)
		a[n] = XInternAtom(dpy, names[n], False);
	/* Only the login start waits: cwm publishes its properties as it starts. */
	for (n = 0; !cwm_ready(); n++) {
		if (!wait_cwm)
			errx(1, "requires cwm");
		if (n == 100)
			errx(1, "cwm did not become ready");
		(void)drain();
		usleep(50000);
	}
	while (refresh())
		continue;
	warnx("watching cwm on %s (Ctrl+C to stop)", DisplayString(dpy));
	for (;;) {
		XNextEvent(dpy, &e);
		update = relevant(&e);
		update |= drain();
		while (update)
			update = refresh();
	}
}
