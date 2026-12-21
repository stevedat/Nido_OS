SHELL := /bin/bash
ARCH ?= amd64
UBUNTU_CODENAME ?= resolute

.PHONY: help check assets fetch-packages iso iso-arm64 iso-arm64-fast clean

help:
	@echo "NidoOS Public Transparent ISO Builder"
	@echo ""
	@echo "Targets:"
	@echo "  make check                         Run syntax, ShellCheck, self-tests & repo hygiene audit"
	@echo "  make assets                        Generate deterministic PNG/GRUB branding assets"
	@echo "  make fetch-packages ARCH=amd64     Fetch & GPG-verify signed NidoOS .debs from apt.nido-holdings.com"
	@echo "  make iso                           Build x86_64 (amd64) NidoOS ISO (requires Linux root/Docker)"
	@echo "  make iso-arm64                     Build arm64 NidoOS ISO"
	@echo "  make iso-arm64-fast                Fast local arm64 build using external workspace (EXT_DIR=...)"
	@echo "  make clean                         Remove local work/ and fetched packages/"

check:
	bash tests/verify_public_repo.sh

assets:
	python3 branding/generate-assets.py

fetch-packages:
	python3 scripts/fetch_signed_apt_packages.py \
		--arch "$(ARCH)" \
		--suite "$(UBUNTU_CODENAME)" \
		--keyring keyrings/ubuntu-nido.asc \
		--dist-dir packages/dist \
		--native-dir packages/dist/native \
		--vendor-dir packages/vendor

iso: assets
	cd iso-builder && sudo ./build.sh

iso-arm64: assets
	cd iso-builder && sudo TARGET_ARCH=arm64 ./build.sh

iso-arm64-fast:
	bash iso-builder/scripts/local-arm64.sh

clean:
	rm -rf packages iso-builder/work iso-builder/checksums iso-builder/*.iso iso-builder/*.manifest
