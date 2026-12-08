PYTHON ?= python3
PREFIX ?= $(shell "$(PYTHON)" -c 'import sys; print(sys.prefix)')
MANDIR ?= $(PREFIX)/share/man
MANPAGE := share/man/man1/yhwh.1
MAN_DEST = $(DESTDIR)$(MANDIR)/man1/yhwh.1

LOCAL_TRINITY ?= $(if $(and $(wildcard ../yhwh-el/pyproject.toml),$(wildcard ../yhwh-shaddai/pyproject.toml),$(wildcard ../yhwh-three/pyproject.toml)),1,0)
ifeq ($(LOCAL_TRINITY),1)
TRINITY := ../yhwh-el ../yhwh-shaddai ../yhwh-three
endif

.PHONY: help install develop uninstall install-man uninstall-man pypi
help:
	@printf '%s\n' 'make install        Install YHWH and its three default interfaces' \
	  'make develop        Install the launcher in editable mode' \
	  'make uninstall      Uninstall the launcher from the selected Python' \
	  'make install-man    Install the yhwh(1) manual to MANDIR' \
	  'make uninstall-man  Remove the matching manual from MANDIR' \
	  'make pypi           Build and check the release artifacts'

install:
	"$(PYTHON)" -m pip install $(TRINITY) .

develop:
	"$(PYTHON)" -m pip install $(TRINITY) -e .

uninstall:
	"$(PYTHON)" -m pip uninstall -y yhwh

install-man:
	install -D -m 644 "$(MANPAGE)" "$(MAN_DEST)"

uninstall-man:
	@if cmp -s "$(MANPAGE)" "$(MAN_DEST)"; then rm -- "$(MAN_DEST)"; fi

pypi:
	"$(PYTHON)" -m build
	"$(PYTHON)" -m twine check --strict dist/*
