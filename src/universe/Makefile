PREFIX ?= $(abspath ../..)

.PHONY: all dst install src check help
all: dst

dst: dst/bin/universe dst/bin/world dst/bin/place dst/bin/name dst/lib/sh/universe dst/etc/worlds dst/etc/path

dst/bin/%: src/bin/%
	mkdir -p $(@D)
	install -m 755 $< $@

dst/bin/world dst/bin/place dst/bin/name: dst/bin/universe
	ln -sf universe $@

dst/lib/sh/%: src/lib/sh/%
	mkdir -p $(@D)
	install -m 644 $< $@

dst/etc/%: src/etc/%
	mkdir -p $(@D)
	install -m 644 $< $@

src:
	@test -f src/bin/universe

install: dst
	@bin/install "$(DESTDIR)$(PREFIX)"

check: dst
	@bin/check

help:
	@printf '%s\n' 'make          stage the prefix in dst/' 'make check    try two worlds in a temporary directory' 'make install  install to PREFIX' 'make help     show this list'
