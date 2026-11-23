# Sinai

Sinai is the ix root filesystem at **/mnt/sinai**. The YHWH Makefile
delegates to the [root home](https://github.com/doubleunix/root). Set
**IX_HOME** to the root checkout if it lives outside **~/src/doubleunix/root**.

~~~sh
sudo make world
sudo make chroot
~~~

At the prompt, try a pipe and a prayer.

~~~sh
echo 'hello from sinai' | tr a-z A-Z
printf 'hello from sinai\n' | lord 'Uppercase this line.'
yhwh shell
~~~

Set **GEN_URL**, **GEN_MODEL** and optionally **GEN_KEY** to use a model
endpoint from Sinai. The chroot passes those settings to gen. **make -C /**
lists the guest's commands. **make enterprise** fetches the Git repositories
into the current user's source tree.

The original **exec/bin/sinai** built Toybox and musl from source and
connected lord to its host agent with a session-local Unix socket. That
prototype is the starting point for ix. See the [ix manual](https://github.com/doubleunix/ix)
for the bootable and container builds.
