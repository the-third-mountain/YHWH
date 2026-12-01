.DEFAULT_GOAL := help
JWNIX ?= ../../../Zanmen/os/jwnix
PROOF_TARGET ?= host
LORD ?= $(shell command -v lord)

.PHONY: help check chroot chroot-lord qemu qemu-lord lord generate independent
help:
	@printf '%s\n' 'check        local shell and prefix checks' \
		'chroot       Linux check with read-only host toolchain mounts' \
		'chroot-lord  send a live request from Linux through a host relay' \
		'qemu         boot and check the jwnix shell' \
		'qemu-lord    test live Codex and shell generation over COM2' \
		'lord         send a live Codex smoke request' \
		'generate     change gen and rebuild using a live agent' \
		'independent  check login and live Codex from the current system'
check:
	+@$(MAKE) -C ../nsh check tty
	+@$(MAKE) -C ../universe check
	@bin/proof host
chroot:
	@bin/proof chroot
chroot-lord:
	@bin/proof chroot-lord
qemu:
	+@$(MAKE) -C "$(JWNIX)" smoke
qemu-lord:
	+@$(MAKE) -C "$(JWNIX)" smoke-gen LORD="$(LORD)"
lord:
	@bin/check-lord
generate:
	@bin/proof "gen-$(PROOF_TARGET)"
independent:
	@lord auth status codex
	@bin/check-lord
