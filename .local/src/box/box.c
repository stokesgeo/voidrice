/*
 * box: run a program, and all it runs, in an unveil(2) box.
 *	box [-u perms:path ...] program [arg ...]
 * Each -u unveils path with perms (r, w, x, c). The list is then locked
 * and execpromises are set: only then does the kernel keep the list across
 * execve, and fork copies both, so every descendant stays in the box. The
 * promises leave out the setuid path, so doas and su cannot run, and
 * "error" makes a forbidden call fail instead of killing the process.
 */

#include <err.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define PROMISES "stdio rpath wpath cpath dpath fattr chown flock unix dns " \
	"inet tty proc exec getpw ps vminfo sendfd recvfd prot_exec error"

static void
usage(void)
{
	fprintf(stderr, "usage: box [-u perms:path ...] program [arg ...]\n");
	exit(2);
}

int
main(int argc, char *argv[])
{
	char *path;
	int ch;

	if (pledge("stdio rpath wpath cpath exec unveil", NULL) == -1)
		err(1, "pledge");
	while ((ch = getopt(argc, argv, "u:")) != -1) {
		switch (ch) {
		case 'u':
			if ((path = strchr(optarg, ':')) == NULL || path[1] != '/')
				errx(2, "%s: want perms:/path", optarg);
			*path++ = '\0';
			if (unveil(path, optarg) == -1)
				err(1, "unveil %s", path);
			break;
		default:
			usage();
		}
	}
	argc -= optind;
	argv += optind;
	if (argc == 0)
		usage();
	if (unveil(NULL, NULL) == -1)
		err(1, "unveil");
	if (pledge("stdio exec", PROMISES) == -1)
		err(1, "pledge");
	execvp(argv[0], argv);
	err(127, "%s", argv[0]);
}
