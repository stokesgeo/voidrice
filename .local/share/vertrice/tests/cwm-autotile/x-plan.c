/* Exercise the actual proposal/send boundary on an owned X server. */
#include <xcb/randr.h>

static xcb_randr_get_crtc_transform_reply_t *transform_reply(xcb_connection_t *,
    xcb_randr_get_crtc_transform_cookie_t, xcb_generic_error_t **);

#define xcb_randr_get_crtc_transform_reply transform_reply
#define main watcher_main
#include "cwm-autotile.c"
#undef main
#undef xcb_randr_get_crtc_transform_reply

static const char *transform_fixture;

/* Xvfb cannot set a transform. Substitute only the reply under test. */
static xcb_randr_get_crtc_transform_reply_t *
transform_reply(xcb_connection_t *conn, xcb_randr_get_crtc_transform_cookie_t cookie,
    xcb_generic_error_t **error)
{
	xcb_randr_get_crtc_transform_reply_t *reply;

	reply = xcb_randr_get_crtc_transform_reply(conn, cookie, error);
	if (reply == NULL || transform_fixture == NULL)
		return reply;
	if (!strcmp(transform_fixture, "unreadable")) {
		free(reply);
		return NULL;
	}
	reply->has_transforms = 1;
	if (!strcmp(transform_fixture, "scaled"))
		reply->current_transform.matrix11 *= 2;
	else
		reply->pending_transform.matrix11 *= 2;
	return reply;
}

static Display *owner;
static Window client;

static void
put(Window w, Atom key, Atom type, unsigned long *v, int n)
{
	XChangeProperty(owner, w, a[key], type, 32, PropModeReplace,
	    (unsigned char *)v, n);
}

static void
set(Window w, Atom key, Atom type, unsigned long v)
{
	put(w, key, type, &v, 1);
}

static struct topology
propose(struct plan *p, struct tile *t)
{
	read_clients(p);
	observe(p);
	if (!sample(p) || p->nwin != 1 || p->win[0] != client)
		errx(1, "fixture did not produce a solo plan");
	read_box(p);
	layout(p, t);
	if (!fits(p, t))
		errx(1, "fixture plan should fit");
	return topology();
}

static void
requests(int expected, const char *label)
{
	XEvent e;
	int n = 0;

	/* Sync both connections so absence of a request is observable. */
	XSync(dpy, False);
	XSync(owner, False);
	while (XCheckTypedEvent(owner, ConfigureRequest, &e)) {
		if (e.xconfigurerequest.window != client)
			errx(1, "%s: unexpected ConfigureRequest target", label);
		n++;
	}
	if (n != expected)
		errx(1, "%s: saw %d ConfigureRequests, expected %d", label, n,
		    expected);
}

int
main(int argc, char **argv)
{
	struct plan p;
	struct tile t[MAXCLIENTS];
	struct topology before;
	XSizeHints hints = { 0 };
	unsigned long ids[3], work[4 * CWM_GROUPS] = { 0 };
	Window input;
	Pixmap pix;
	int i, error;

	if ((owner = XOpenDisplay(NULL)) == NULL ||
	    (dpy = XOpenDisplay(NULL)) == NULL)
		errx(1, "cannot open the test display");
	root = DefaultRootWindow(dpy);
	rw = DisplayWidth(dpy, 0);
	rh = DisplayHeight(dpy, 0);
	old_error = XSetErrorHandler(xerror);
	if (!XRRQueryExtension(dpy, &rr, &error))
		errx(1, "missing RandR");
	for (i = 0; i < (int)nitems(names); i++)
		a[i] = XInternAtom(dpy, names[i], False);
	wm = XCreateSimpleWindow(owner, root, 0, 0, 1, 1, 0, 0, 0);
	client = XCreateSimpleWindow(owner, root, 100, 100, 220, 90, 0, 0, 0);
	XMapWindow(owner, client);
	set(root, CHECK, XA_WINDOW, wm);
	set(wm, CHECK, XA_WINDOW, wm);
	if (argc == 2 && strcmp(argv[1], "scaled") &&
	    strcmp(argv[1], "unreadable")) {
		if (!strcmp(argv[1], "root"))
			set(root, LIST, XA_WINDOW, root);
		else if (!strcmp(argv[1], "none"))
			set(root, LIST, XA_WINDOW, None);
		else if (!strcmp(argv[1], "wm"))
			set(root, LIST, XA_WINDOW, wm);
		else
			errx(2, "unexpected fixture argument");
		XSync(owner, False);
		read_clients(&p);
		errx(2, "accepted an impossible client ID");
	}
	set(root, CURRENT, XA_CARDINAL, 1);
	set(client, DESKTOP, XA_CARDINAL, 1);
	work[6] = work[10] = rw;
	work[7] = work[11] = rh;
	put(root, WORK, XA_CARDINAL, work, nitems(work));
	input = XCreateWindow(owner, root, 0, 0, 1, 1, 0, 0, InputOnly,
	    CopyFromParent, 0, NULL);
	pix = XCreatePixmap(owner, root, 1, 1, DefaultDepth(owner, 0));
	ids[0] = input;
	ids[1] = pix;
	ids[2] = client;
	put(root, LIST, XA_WINDOW, ids, nitems(ids));
	XSelectInput(owner, root, SubstructureRedirectMask);
	XSync(owner, False);
	XSelectInput(dpy, root, PropertyChangeMask | SubstructureNotifyMask);

	before = propose(&p, t);
	if (nage != 1)
		errx(1, "observed an InputOnly window or a pixmap as a client");
	if (argc == 2) {
		transform_fixture = argv[1];
		submit(&p, t, before);
		errx(2, "did not refuse the %s transform at submit", argv[1]);
	}
	set(root, CURRENT, XA_CARDINAL, 2);
	set(client, DESKTOP, XA_CARDINAL, 2);
	XSync(owner, False);
	if (submit(&p, t, before))
		errx(1, "submitted the old group plan");
	requests(0, "queued group switch");

	before = propose(&p, t);
	set(client, STATE, XA_ATOM, a[FREEZE]);
	XSync(owner, False);
	XSync(dpy, False);
	/* Isolate the resample check from the queued-event guard. */
	if (!drain() || submit(&p, t, before))
		errx(1, "did not reject a newly frozen window on resample");
	requests(0, "resampled freeze");

	XDeleteProperty(owner, client, a[STATE]);
	XSync(owner, False);
	(void)drain();
	before = propose(&p, t);
	set(client, STATE, XA_ATOM, a[FREEZE]);
	XDeleteProperty(owner, client, a[STATE]);
	XSync(owner, False);
	if (submit(&p, t, before))
		errx(1, "ignored queued state changes between matching samples");
	requests(0, "queued freeze and thaw");

	hints.flags = PMaxSize;
	hints.max_width = hints.max_height = 1;
	XSetWMNormalHints(owner, client, &hints);
	XSync(owner, False);
	(void)drain();
	if (refresh() || nlast != 0)
		errx(1, "recorded a plan blocked by size hints");
	requests(0, "blocked size hints");
	XDeleteProperty(owner, client, XA_WM_NORMAL_HINTS);
	XSync(owner, False);
	XSync(dpy, False);
	if (!drain())
		errx(1, "did not wake on new size hints");
	transform_fixture = "pending";
	if (refresh() || nlast != 1 || lastgroup != 2)
		errx(1, "did not retry the stable plan with a pending-only transform");
	transform_fixture = NULL;
	requests(1, "stable retry after size hints change (pending-only transform)");
	XSetWMNormalHints(owner, client, &hints);
	XSync(owner, False);
	XSync(dpy, False);
	if (!drain() || refresh())
		errx(1, "did not reconcile hints on an unchanged plan");
	requests(0, "hints alone after successful layout");

	XDeleteProperty(owner, root, a[LIST]);
	XDeleteProperty(owner, root, a[CURRENT]);
	XDeleteProperty(owner, root, a[CHECK]);
	XDeleteProperty(owner, root, a[WORK]);
	XCloseDisplay(owner);
	XCloseDisplay(dpy);
	return 0;
}
