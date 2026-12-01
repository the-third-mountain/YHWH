PREFIX ?= $(abspath ../..)
LORD ?= lord
PYTHON ?= python3
BASH_CORE ?= $(shell bin/bash-core '$(PREFIX)')

.PHONY: dst src install check tty help force
dst: dst/bin/sh dst/bin/bash dst/lib/nsh/bash

dst/bin/sh: src/nsh.c
	@mkdir -p dst/bin
	$(CC) $(CPPFLAGS) $(CFLAGS) $(LDFLAGS) -o $@ $< $(LDLIBS)

dst/bin/bash: dst/bin/sh
	cp $< $@

dst/lib/nsh/bash: force
	@mkdir -p dst/lib/nsh
	@cmp -s '$(BASH_CORE)' $@ || install -m 755 '$(BASH_CORE)' $@

force:

src:
	$(LORD) -f 'Reconcile src/*.c with gen. Use Git history and working-tree changes when available. Only change the source and leave compilation to make dst.'

install: dst
	@bin/install '$(PREFIX)'

check: dst
	@bin/check '$(CURDIR)/dst' '$(CURDIR)/gen'

tty: dst
	@$(PYTHON) lib/ttycheck.py '$(CURDIR)/dst/bin/sh'

help:
	@printf '%s\n' 'dst      compile with cc and stage sh and bash' 'check    run the examples in gen' 'tty      try PATH, Tab, and Ctrl-L in a terminal' 'src      update C from gen with lord' 'install  copy dst to PREFIX (default ../..)' 'gen stays in this place, so edit it here.'
