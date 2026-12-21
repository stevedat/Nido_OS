# Contributing to NidoOS

Thank you for your interest in improving **NidoOS**! Whether you are reporting a bug on real hardware, testing a Live ISO in a VM, translating documentation, or submitting a patch to the ISO build recipes under `iso-builder/`, your feedback helps make NidoOS better.

## Ways to Contribute

1. **Report bugs & hardware findings:** Open a structured report on [GitHub Issues](https://github.com/stevedat/Nido_OS/issues/new/choose). Include your architecture (`amd64` or `arm64`), virtualization/hardware model, and sanitized `nido-doctor` output (never include tokens or private keys).
2. **Ask questions & share ideas:** Join [GitHub Discussions](https://github.com/stevedat/Nido_OS/discussions).
3. **Improve OS build recipes & documentation:** Open-source build recipes under `iso-builder/` are licensed under [Apache-2.0](iso-builder/LICENSE).
4. **Report security issues privately:** Never disclose vulnerabilities in public issues. Follow [docs/SECURITY.md](docs/SECURITY.md) and email `contact@nido-holdings.com`.

## Local Verification Before Opening a Pull Request

Every pull request must pass the full local verification suite cleanly:

```sh
make check
```

`make check` verifies shell syntax (`bash -n` / `sh -n`), ShellCheck (`-S warning`), branding asset generation, `.deb` packaging and secret leak checks, GRUB boot config idempotency, APT repository metadata, AI policy parity, and public repository hygiene.

### Repository Hygiene Rules

- Never commit compiled binaries (`.deb`, `.iso`, `.dmg`, `.zip`, `.tar.gz`), private keys, `.env*` secrets, or local developer paths.
- Keep commits focused and use clear commit messages (e.g., `fix(iso): ...`, `docs(website): ...`).
- Use `.webp` or `.jpg` for screenshots (see [docs/SCREENSHOTS.md](docs/SCREENSHOTS.md)) so assets stay lightweight and clean.

## License & Code of Conduct

By participating in this project, you agree to abide by our [Code of Conduct](CODE_OF_CONDUCT.md). Contributions to `iso-builder/` are accepted under the [Apache License 2.0](iso-builder/LICENSE); see [LICENSE](LICENSE) for full two-layer distribution terms.
