.DEFAULT_GOAL := yhwh
APP_DIR := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
WORKSPACE ?= $(CURDIR)
NODE ?= node
ADB ?= adb
export YHWH_ANDROID_SIDE_BY_SIDE ?= 0
export YHWH_NODE := $(shell command -v $(NODE))
.PHONY: yhwh help deps build run develop install uninstall check test test-ui three three-build three-check obsidian obsidian-build obsidian-check obsidian-install company company-check clean package nix-shell
help:
	@cat "$(APP_DIR)/etc/make-help.txt"
node_modules/.package-lock.json: package.json package-lock.json
	npm ci --include=dev
	touch "$@"
deps: node_modules/.package-lock.json
build: deps
	$(NODE) bin/build.cjs

yhwh: deps
	$(NODE) bin/build.cjs default
	cd "$(WORKSPACE)" && "$(APP_DIR)/bin/yhwh" open default $(if $(THEME),--theme "$(THEME)",)
run:
	cd "$(WORKSPACE)" && "$(APP_DIR)/bin/yhwh" open default
develop install: build
	$(NODE) bin/prefix.cjs $@ $(if $(PREFIX),"$(PREFIX)",)
	$(NODE) bin/desktop.cjs $@ "$(if $(PREFIX),$(PREFIX),$(HOME)/world$(if $(filter install,$@),/mnt/sinai,))"
uninstall:
	$(NODE) bin/prefix.cjs uninstall $(if $(PREFIX),"$(PREFIX)",)
	$(NODE) bin/desktop.cjs uninstall
check: verify-deps
	$(NODE) bin/build.cjs
	$(MAKE) test
	$(NODE) src/yhwh-mobile/test/ui.cjs
	$(NODE) bin/default/headless.cjs src/yhwh-default/test/ui.cjs src/yhwh-default/test/keys-ui.cjs src/yhwh-three/test/ui.cjs src/yhwh-default/test/initial-ui.cjs
test: verify-deps
	$(NODE) --test test/*.test.cjs
	$(NODE) --test src/yhwh-default/test/*.test.cjs
	$(NODE) --test src/yhwh-three/test/*.test.cjs
	$(NODE) --test src/yhwh-mobile/test/*.test.cjs
	npm --prefix src/yhwh-obsidian run check
	npm --prefix src/yhwh-obsidian test
	$(MAKE) company-check
test-ui: build
	$(NODE) src/yhwh-default/test/ui.cjs
	$(NODE) src/yhwh-default/test/keys-ui.cjs
	$(NODE) src/yhwh-three/test/ui.cjs
three-build: deps
	$(NODE) bin/build.cjs three
three: three-build
	cd "$(WORKSPACE)" && "$(APP_DIR)/bin/yhwh" open three $(if $(OPEN),"$(OPEN)",)
three-check: three-build
	$(NODE) --test src/yhwh-three/test/*.test.cjs
	$(NODE) bin/default/headless.cjs src/yhwh-three/test/ui.cjs
.PHONY: sinammon sinammon-build sinammon-install sinammon-check sinnamon sinnamon-install
sinammon-build: deps
	$(NODE) bin/build.cjs sinammon
sinammon: deps
	cd "$(WORKSPACE)" && "$(APP_DIR)/bin/sinammon" $(if $(OPEN),-- "$(OPEN)",)
sinammon-install: sinammon-build
	$(NODE) bin/sinammon --check-runtime
	$(NODE) bin/gtk/install.cjs
sinnamon: sinammon
sinnamon-install: sinammon-install
sinammon-check: sinammon-build
	$(NODE) bin/sinammon --check-runtime
	$(NODE) --test src/yhwh-sinammon/test/*.test.cjs
obsidian:
	./bin/yhwh-obsidian --help
obsidian-build: deps
	$(NODE) bin/build.cjs obsidian
obsidian-check: verify-deps
	npm --prefix src/yhwh-obsidian run check
	npm --prefix src/yhwh-obsidian test
obsidian-install: obsidian-build
	@test -n "$(VAULT)" || { printf '%s\n' 'Use VAULT=/path/to/vault'; exit 1; }
	cd "$(WORKSPACE)" && "$(APP_DIR)/bin/yhwh-obsidian" install "$(VAULT)"
company: deps
	$(NODE) bin/company/start.cjs
company-check: verify-deps
	npm --prefix src/company test
clean:
	$(NODE) -e 'require("node:fs").rmSync("var/tmp/yhwh",{recursive:true,force:true})'
package: build
	mkdir -p var/tmp/yhwh/packages
	npm pack --pack-destination var/tmp/yhwh/packages
nix-shell:
	nix-shell src/yhwh-default/shell.nix

.PHONY: verify-deps
verify-deps:
	@$(NODE) -e 'try { require.resolve("esbuild"); require.resolve("@inquirer/prompts"); } catch { console.error("Dependencies missing. Run make deps first."); process.exit(1); }'

.PHONY: mobile-build mobile-sync mobile-check android android-apk android-run ios
mobile-build: deps
	$(NODE) bin/build.cjs mobile
mobile-sync: mobile-build
	./node_modules/.bin/cap sync
mobile-check: mobile-build
	$(NODE) --test test/initial.test.cjs
	$(NODE) --test src/yhwh-mobile/test/*.test.cjs
	$(NODE) src/yhwh-mobile/test/ui.cjs
android: deps
	$(NODE) bin/mobile/prepare.cjs android sync
	./node_modules/.bin/cap open android
android-apk: deps
	$(NODE) bin/mobile/prepare.cjs android sync
	@# When no SDK is configured on NixOS, supply JDK, SDK, and its native aapt2.
	@# The shared UI is already freshly built, synced and verified above.
	@if [ -f /etc/NIXOS ] && [ -z "$${ANDROID_HOME}$${ANDROID_SDK_ROOT}" ]; then \
		cd src/yhwh-mobile/android && nix-shell ../shell.nix --run './gradlew assembleDebug -x :app:prepareYhwhWeb'; \
	else \
		cd src/yhwh-mobile/android && ./gradlew assembleDebug -x :app:prepareYhwhWeb; \
	fi
	cp src/yhwh-mobile/android/app/build/outputs/apk/debug/app-debug.apk var/tmp/yhwh/mobile/yhwh$(if $(filter 1,$(YHWH_ANDROID_SIDE_BY_SIDE)),-dev)-debug.apk
android-run:
	+@sh bin/mobile/android-run.sh "$(ADB)" $(MAKE) android-apk
ios: mobile-build
	./node_modules/.bin/cap sync ios
	./node_modules/.bin/cap open ios
