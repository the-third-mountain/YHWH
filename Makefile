.DEFAULT_GOAL := yhwh
WORKSPACE ?= $(CURDIR)
REPO_DIR := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
APP_DIR := $(REPO_DIR)/yhwh
SHADDAI_DIR := $(APP_DIR)/shaddai
ROOT_HOME := $(abspath $(REPO_DIR)/../../..)
IX_HOME ?= $(if $(wildcard $(ROOT_HOME)/ports.mk),$(ROOT_HOME),$(HOME)/src/doubleunix/root)
TARGETS := yhwh deps build run develop uninstall check test test-ui three three-build three-check obsidian obsidian-build obsidian-check obsidian-install company company-check clean package nix-shell mobile-build mobile-sync mobile-check android android-apk android-run ios
.PHONY: $(TARGETS) help tty tty-deps tty-build tty-check world chroot
$(TARGETS):
	$(MAKE) -C "$(APP_DIR)" WORKSPACE="$(WORKSPACE)" $@

.PHONY: install
ifeq ($(PORT_INSTALL),1)
install:
	+$(MAKE) -C "$(APP_DIR)" install PREFIX="$(DESTDIR)$(PREFIX)/lib/hello/YHWH"
	install -d "$(DESTDIR)$(PREFIX)/bin"
	@test "$$(readlink "$(DESTDIR)$(PREFIX)/bin/yhwh-el")" = '../lib/hello/YHWH/bin/yhwh-default' || \
	    ln -sT ../lib/hello/YHWH/bin/yhwh-default "$(DESTDIR)$(PREFIX)/bin/yhwh-el"
else
install:
	+$(MAKE) -C "$(APP_DIR)" WORKSPACE="$(WORKSPACE)" install
endif

help:
	@$(MAKE) --no-print-directory -C "$(APP_DIR)" help
	@printf '%s\n' '' 'make tty             Open Shaddai in a terminal (OPEN=PATH)' \
	    'make tty-deps        Set up the Shaddai Python environment' \
	    'make tty-build       Build the Shaddai console diagnostic' \
	    'make tty-check       Test Shaddai in a PTY' \
	    'make world           Build the Sinai root at /mnt/sinai' \
	    'make chroot          Enter Sinai'

world chroot:
	+$(MAKE) -C "$(IX_HOME)" $@

tty-deps:
	$(MAKE) -C "$(SHADDAI_DIR)" deps

tty-build: tty-deps
	$(MAKE) -C "$(SHADDAI_DIR)" build

tty: tty-deps
	cd "$(WORKSPACE)" && \
	    YHWH_HOME="$${YHWH_HOME:-$(REPO_DIR)}" PATH="$(APP_DIR)/bin:$$PATH" \
	    "$(SHADDAI_DIR)/bin/shaddai" $(if $(OPEN),-- "$(OPEN)")

tty-check: tty-deps
	$(MAKE) -C "$(SHADDAI_DIR)" check
