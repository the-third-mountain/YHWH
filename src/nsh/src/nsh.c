#define _XOPEN_SOURCE 700
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#ifdef __linux__
#include <sys/auxv.h>
#endif

static char *launcher_path(char *path, const char *command)
{
#ifdef __linux__
    const char *execfn = (const char *)getauxval(AT_EXECFN);

    if (realpath("/proc/self/exe", path))
        return path;
    /* For scripts, argv[0] names the interpreter and AT_EXECFN names the script. */
    if (execfn && !strchr(command, '/'))
        command = execfn;
#endif
    return realpath(command, path);
}

static void exec_core(char *path, char **argv)
{
    const char core[] = "/../lib/nsh/bash";
    char *base;
    struct stat launcher;
    struct stat backend;

    if (stat(path, &launcher) < 0)
        return;
    base = strrchr(path, '/');
    if ((size_t)(base - path) > PATH_MAX - sizeof(core)) {
        errno = ENAMETOOLONG;
        return;
    }
    memcpy(base, core, sizeof(core));
    if (stat(path, &backend) < 0)
        return;
    if (launcher.st_dev == backend.st_dev && launcher.st_ino == backend.st_ino) {
        errno = ELOOP;
        return;
    }
    execv(path, argv);
}

int main(int argc, char **argv)
{
    char path[PATH_MAX];

    if (argc == 0)
        return 126;

    if (launcher_path(path, argv[0]))
        exec_core(path, argv);
    fprintf(stderr, "%s: cannot start the Bash core: %s\n", argv[0], strerror(errno));
    return 126;
}
