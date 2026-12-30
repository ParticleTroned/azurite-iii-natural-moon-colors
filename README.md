# Azurite III - Natural Moon Colors

The current builder and installer checks live in
[build/azurite-moon-2.2.4](build/azurite-moon-2.2.4).
The versioned directories retain the relative paths used by earlier builds.

## Build and validate

Run from the worktree root with Python 3.12. To build just the public
exterior package, omit `--helios-evaluation`. The validator checks both
packages, including the FOMOD Plus regression.

```powershell
python -B build/azurite-moon-2.2.4/package.py --helios-evaluation
python -B build/azurite-moon-2.2.4/validate.py
```

The builder writes to its own version directory. It reads the 2.1.3
base archive from `artifacts/releases/` and the weather plugins from
`build/azurite-moon-2.2.0/inputs/`. The validator also reads the public
and Helios evaluation archives for 2.2.3 from `artifacts/releases/`.
A fresh Git checkout needs these local inputs.

## Local files

- `artifacts/releases/` holds release packages and Helios author materials.
- `artifacts/` holds the separate Synergy DALC Fix Local 2 FOMOD and
  versioned photo sets. The Local 2 add-on targets the Synergy copy of
  DALC Fix 1.0.33 with Alluring Sunsets.
- `build/moon-*/` holds local test outputs and capture data.

The plugin inputs, generated packages, screenshots, and game logs stay
local. Git tracks the source and build instructions.
