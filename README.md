# Azurite III - Natural Moon Colors

This patch neutralizes the night Moon Glare tint added by Azurite
Weathers III. It keeps weather-specific brightness and uses the player's
moon textures. The main 2.2.4 installer selects one exterior ESP. It works
independently of optional preset tools. Reinstall after changing weather
plugins and load the ESP after the exterior weather mods.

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

The historical scripts preserve the original release layouts. The
Helios evaluation build is separate from the exterior release. Game
files, third-party inputs and generated packages are excluded from Git.

## License and credits

The original builder, validators and documentation use the [MIT
License](LICENSE). The XML helper comes from ParticleTroned's
[Community Shaders packaging work](https://github.com/ParticleTroned/skyrim-community-shaders/commit/a7ef0204049014a979c1a56a24daad46c40e52e8).
The license grants no rights to game data, weather records, textures,
presets or other mods. Obtain those separately and follow their authors'
permissions before sharing generated files.

## Optional MO2 tool

The [DALC compatibility tool](tools/dalc/README.txt) builds an extra
mod for the active KreatE preset. It runs only when requested in MO2.
The code and documentation under `tools/dalc/` are copyright 2026
ParticleTroned and licensed under [GNU GPL version 3 only](tools/dalc/COPYING).
The shared 2.2.4 builder code retains its MIT notice. MO2, PyQt6 and
third-party data are separate dependencies.
