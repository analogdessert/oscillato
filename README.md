# Oscillato Official Preset Library

The official Analog Dessert preset library for **Oscillato** lives in [`patches/`](patches/README.md).

- **Feed URL:** `https://raw.githubusercontent.com/analogdessert/oscillato/HEAD/patches/oscillato-presets.json`
- **Add new presets:** drop `.oscillato` files into `patches/presets/<bank>/` (with optional `<name>.notes.txt`) and push to `main`. The GitHub Action in `.github/workflows/build-feed.yml` validates, builds, and commits the static feed and release pack `.zip` automatically.
