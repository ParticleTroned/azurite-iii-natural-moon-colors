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

Use Python 3.12 from the repository root. The current builder uses only
the standard library. The optional [DALC tool](https://github.com/ParticleTroned/azurite-iii-natural-moon-colors/tree/Dalc)
is on the `Dalc` branch, which also includes the main builder.

Run the installer selection tests from a fresh clone without any mods or
previous release ZIPs. This checks the FOMOD Plus regression and the
mapping from active plugins and saved choices to installer folders.

```powershell
python -B build/azurite-moon-2.2.4/validate.py --installer-only
```

### Exterior release

To build every option in the public FOMOD, place these six unmodified
files under `inputs/`. These are build inputs. Players only need the
mods they use. Keep the two editions of Burjak's patch separate.

| Source | Path relative to `inputs/` |
| --- | --- |
| [Azurite Weathers III 3.35](https://www.nexusmods.com/skyrimspecialedition/mods/42731) | `Azurite Weathers III.esp` |
| [Alluring Sunsets and Sunrises 1.0](https://www.nexusmods.com/skyrimspecialedition/mods/119148) | `Azurite Sunsets.esp` |
| [Hide Those Moons 2.0](https://www.nexusmods.com/skyrimspecialedition/mods/132456) | `Azurite Weathers III - Hide Those Moons.esp` |
| [True Storms SE 1.0.3](https://www.nexusmods.com/skyrimspecialedition/mods/2472) | `TrueStormsSE.esp` |
| [True Storms x Azurite III Patch 1, Main](https://www.nexusmods.com/skyrimspecialedition/mods/165197) | `True Storm x Azurite III Patch.esp` |
| [True Storms x Azurite III Patch 1, Fusion](https://www.nexusmods.com/skyrimspecialedition/mods/165197) | `Fusion/True Storm x Azurite III Patch.esp` |

```powershell
python -B build/azurite-moon-2.2.4/package.py
python -B build/azurite-moon-2.2.4/validate.py
```

Both commands accept `--inputs "<directory>"` for a shared input folder.
The builder checks the SHA-256 values in `base.py` and `weather.py` and
writes the ZIP beside `package.py`. The validator checks the archive,
plugin masters and weather selection. It compares all 32 ESPs with the
2.2.3 baseline using a digest of their paths and contents.

### Private Helios evaluation

To also build the separate 128-variant evaluation ZIP, add the following
files from [Helios](https://www.nexusmods.com/skyrimspecialedition/mods/181533)
and pass `--helios-evaluation` to both commands. The public ZIP always
excludes Helios records.

| Version | Path relative to `inputs/` |
| --- | --- |
| 1.01 | `Helios101/Helios_Azurite III.esp` |
| 2.01 | `Helios201/Helios_Azurite III.esp` |
| 2.01 True Storms add-on | `Helios_Azurite III_True Storms.esp` |

Keep `inputs/` private. On another machine, restore that folder locally
or obtain the listed versions again. Older versioned scripts retain
their original file layouts and archive dependencies.

## License and credits

The original builder, validators and documentation use the [MIT
License](LICENSE). The XML helper comes from ParticleTroned's
[Community Shaders packaging work](https://github.com/ParticleTroned/skyrim-community-shaders/commit/a7ef0204049014a979c1a56a24daad46c40e52e8).
The license grants no rights to game data, weather records, textures,
presets or other mods. Obtain those separately and follow their authors'
permissions before sharing generated files.
