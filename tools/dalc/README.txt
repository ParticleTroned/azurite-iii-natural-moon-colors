# Natural Moon Colors • DALC Compatibility

Use this optional tool when a KreatE or KonsumE preset overrides the
night moon colors from **Azurite III - Natural Moon Colors 2.2.4**.
If you don't use a weather preset, the main mod works on its own.

## Install or update the tool

Close MO2. Extract the **tool ZIP** alongside `ModOrganizer.exe`, keeping
its folder structure. On update, replace the tool's files together.
Check for `plugins/natural_moon_dalc/__init__.py` and `README.txt` in
that same folder. Start MO2 with Python plugins enabled. The tool targets
MO2 2.5.2 with Python 3.12 and PyQt6.

## Build a patch for this profile

1. Select the intended MO2 profile. Enable the exterior 2.2.4 ESP, its
   masters, the loader and the original preset. Disable older generated
   moon patches in this profile, including any manual Local 2 copy.
2. Open **Tools > Natural Moon Colors - DALC Compatibility**. Check the
   profile, preset, ESP variant and weather count. For a custom preset,
   continue only if you want to neutralize its night moon tint.
3. Choose **Install in MO2** to start installation now. Or choose
   **Save ZIP** and pick an unused filename. Install that **generated ZIP**
   in MO2 as a separate mod for this profile. Keep the tool itself in
   MO2's installation directory.
4. In MO2's left pane, give the generated mod **higher priority** than
   the preset and its edits. Verify that the generated weather INIs win
   the conflicts. In the right pane, load the main ESP after its weather
   masters. The generated mod adds no ESP.

**Help / How to Use** opens this guide from the prompt or a setup message.
Choose **Close** or press **Esc** to return. Reading Help never installs
or saves a patch.

## Rebuild or change profiles

After changing the preset, its edits, weather mods or ESP variant, disable
the old generated patch and rerun the tool. Replace only the generated
mod for the **same profile**. Keep separate outputs for different
profiles. Never merge with or replace the original preset or main mod.

The generated ZIP contains full copies of the changed weather INIs.
Keep it local to this setup. The installer checks plugin names but
cannot recheck the profile, file versions or preset after generation.

## If you can't build a patch

- **No changes needed** means you can leave any old generated patch off.
- **No matching files** means you should check the active preset in
  `KreatE/UserSettings.ini`. The tool reads loose UTF-8 weather INIs.
- **Previous patch detected** means you must disable the generated mod
  before rebuilding. Older manual copies may lack the detection marker.
- **MO2 Overwrite** takes priority over installed mods. If a weather INI
  blocks generation, move that preset edit into an enabled mod and retry.
- **Missing or conflicting plugins** can mean the installed ESP no longer
  matches the active Sunsets, Hide Those Moons or Dragons Change Weather 2
  options. Check the main installer choices and resolve missing masters.
  Burjak Main and Fusion v1 share a filename. Choose the installed edition.
  For other storm combinations, select **Skip shared storm and fog records**
  when available.

## What changes

The tool matches exterior weathers by name and ID. It changes only
`[Colors] MoonGlareNight` in the copies. Each weather retains its
approximate brightness. Zero stays zero. Hide Those Moons 2.0 caps
dimmed weather and keeps hidden weather at zero, even when the ESP omits a
hidden record. Burjak Main and Skip leave all 18 shared storm and fog
records alone. Interiors, daytime colors and moon textures stay unchanged.

## Remove the patch or tool

Disable the generated mod to restore the original preset's weather files.
Removing the tool alone leaves installed patches active. To remove the
tool, close MO2 and remove only `plugins/natural_moon_dalc` from its
installation directory.

## Credits and license

- DALC Fix KreatE Preset by Leostevano (Nexus 103052)
- KreatE and KonsumE by Kitsuune (KreatE on Nexus 83757)

The tool includes no third-party weather presets, ESPs, textures or DLLs.
Copyright 2026 ParticleTroned. The tool is provided as Python source under
GNU GPL version 3 only, without warranty. See COPYING. The bundled
weather.py retains the MIT license in LICENSE.weather.txt. These terms
do not grant permission to redistribute preset files or other mods.
