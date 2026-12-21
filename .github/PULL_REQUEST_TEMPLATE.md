## Summary

<!-- Describe what this change does and why. -->

## Impacted Packages / Files

- [ ] `nido-desktop` / `nido-desktop-settings`
- [ ] `nido-hub` / `nido-ime-bridge`
- [ ] `nidoai-gateway` / `nidoagent-cli`
- [ ] `nidooffice-*` / `iso-builder` / `.github`

## Verification

- [ ] `make check` passes cleanly (all 19 gates)
- [ ] Relevant package `.deb` builds / runtime smoke tests executed

## Security & Hygiene Checklist

- [ ] No secrets, tokens, private keys, or `.env` files introduced
- [ ] No compiled binaries (`.deb`, `.iso`, `.dmg`, `.exe`, `.pem`, `.key`, `.pyc`) staged
- [ ] No local workstation paths or internal environment names added
- [ ] Any external GitHub Actions in `uses:` are pinned to a full 40-char commit SHA
