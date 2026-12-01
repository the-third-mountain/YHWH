.DEFAULT_GOAL := run

PKG := shaddai
PREFIX ?= $(HOME)/.local
PYTHON ?= python3
CFLAGS ?= -O2 -Wall -Wextra
PIP = "$(PYTHON)" -m pip
TEST_PYTHON = $(or $(SHADDAI_PYTHON),$(wildcard .venv/bin/python),$(PYTHON))
LAUNCHER := ../../bin/shaddai

bindir = $(DESTDIR)$(PREFIX)/bin
etcdir = $(DESTDIR)$(PREFIX)/etc
libdir = $(DESTDIR)$(PREFIX)/lib/shaddai/shaddai
libexecdir = $(DESTDIR)$(PREFIX)/libexec

.PHONY: run deps develop build check install clean dist twine push-test pull-test push-prod pull-prod

run:
	$(LAUNCHER) $(ARGS)

ifeq ($(SHADDAI_PYTHON),)
deps: .venv/.ready
endif

.venv/.ready: pyproject.toml shaddai/__init__.py
	"$(PYTHON)" -m venv --system-site-packages .venv
	.venv/bin/python -c 'import prompt_toolkit, pyte, pygments' || $(MAKE) develop PYTHON=.venv/bin/python
	touch "$@"

develop:
	$(PIP) install -e .

build: build/shaddai-console

build/shaddai-console: console.c
	mkdir -p build
	$(CC) $(CPPFLAGS) $(CFLAGS) $(LDFLAGS) -o $@ $< $(LDLIBS)

check: build
	$(LAUNCHER) --doctor
	PYTHONPATH=. "$(TEST_PYTHON)" -m unittest discover -s tests -v

install: build
	install -d "$(bindir)" "$(etcdir)/shaddai" "$(etcdir)/shell" "$(libdir)/defaults" "$(libexecdir)"
	install -m 755 $(LAUNCHER) shaddai-fonts "$(bindir)"
	ln -sf shaddai "$(bindir)/yhwh-tty"
	ln -sf shaddai "$(bindir)/el-shaddai"
	install -m 755 build/shaddai-console "$(libexecdir)"
	install -m 644 shaddai/*.py "$(libdir)"
	install -m 644 ../../etc/shaddai/config.toml ../../etc/shaddai/mpv-input.conf "$(etcdir)/shaddai"
	install -m 644 ../../etc/shell/bshrc "$(etcdir)/shell"
	cp -P shaddai/defaults/config.toml shaddai/defaults/mpv-input.conf shaddai/defaults/bshrc "$(libdir)/defaults"
	install -m 644 shaddai/defaults/bashrc shaddai/defaults/session shaddai/defaults/path "$(libdir)/defaults"

clean:
	rm -rf build dist

dist:
	$(PIP) install build
	rm -rf dist
	"$(PYTHON)" -m build

push-test: repository = testpypi
push-prod: repository = pypi
push-test push-prod: twine
	"$(PYTHON)" -m twine upload --repository $(repository) dist/*.whl dist/*.tar.gz

twine:
	$(PIP) install twine

pull-test:
	@set -e; \
	wheels=$$(mktemp -d); \
	trap 'rm -rf "$$wheels"' EXIT; \
	$(PIP) download --index-url https://test.pypi.org/simple/ --no-deps --only-binary=:all: --dest "$$wheels" $(PKG); \
	$(PIP) install "$$wheels"/*.whl

pull-prod:
	$(PIP) install --upgrade $(PKG)
