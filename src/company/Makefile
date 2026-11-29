.DEFAULT_GOAL := run
APP_DIR := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))/../..
.PHONY: run build test check install develop help
run:
	$(MAKE) -C "$(APP_DIR)" company
build test check install develop help:
	$(MAKE) -C "$(APP_DIR)" $@

.PHONY: run-thwh dawkins
run-thwh dawkins:
	"$(APP_DIR)/bin/thwh" --theme "$(if $(THEME),$(THEME),dawkins)" $(if $(REVIEW_ROOT),--root "$(REVIEW_ROOT)",)

run-yhwh:
	node "$(APP_DIR)/src/tools/company/start.cjs" --theme "$(THEME)"

.PHONY: reset
reset:
	@test -n "$(REVIEW_ROOT)" || { printf '%s\n' 'Use REVIEW_ROOT=/path/to/review'; exit 1; }
	python3 "$(APP_DIR)/lib/company/reset-review.py" --root "$(REVIEW_ROOT)"
	node "$(APP_DIR)/src/tools/company/reset-tutorial.cjs"
