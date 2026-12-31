Natural Moon Colors • DALC Compatibility for MO2
Optional tool 1.0.1 for Azurite III - Natural Moon Colors 2.2.4

The main mod works independently. Use this extra tool only if KonsumE or
KreatE applies a preset that overrides night moon colors. It reads loose
UTF-8 weather INIs in the active preset. It never writes to those files.

Install the tool
Close MO2 and extract the tool ZIP alongside ModOrganizer.exe. Check for
plugins/natural_moon_dalc/__init__.py. Start MO2 with Python plugins
enabled. This build targets MO2 2.5.2 with Python 3.12 and PyQt6.
Keep the tool ZIP out of the game's Data folder.

Build a separate mod for the current profile
1. Enable the main ESP, its masters, the loader and the original preset.
   Disable previous generated patches, including any older Local 2 copy.
   Move weather edits out of MO2 Overwrite into a separate mod first.
2. Select Tools > Natural Moon Colors - DALC Compatibility.
3. Review the preset, variant and weather count. For a custom preset,
   continue only if you want to neutralize its night moon tint.
4. Choose Install in MO2 or Save ZIP. Save ZIP needs an unused filename.
5. Enable the generated mod below the preset and its edits in MO2's
   left pane. Check that the generated weather INIs win any conflicts.
   Keep the main ESP active after the weather masters. No new ESP is needed.

What changes
The tool reads the winning KreatE/UserSettings.ini and the active preset's
Weathers folder. It only edits [Colors] MoonGlareNight in INIs with the
matching exterior weather name and ID. Each file retains its approximate
brightness. Zero stays zero. Hide Those Moons 2.0 caps dimmed weather and
keeps hidden weather at zero, even when the ESP omits a hidden record.
Burjak Main and Skip leave all 18 shared storm and fog records alone.
The tool leaves interiors, daytime colors and moon textures untouched.

When to rebuild
Use a supported exterior 2.2.4 ESP. Match the options to active Sunsets,
Hide Those Moons and Dragons Change Weather 2 plugins. The tool checks
the actual Burjak Main or Fusion v1 file when the selected ESP requires it.
For unsupported storm combinations, use the main installer's Skip option
when available. Fix any missing masters before starting the game.

After changing profiles, presets, weather mods or ESP variants, disable
the old generated mod, rebuild and replace only that generated mod.
Never merge it with the original preset or main mod. Leave outdated
output off even if the tool says no changes are needed. A marker detects
an active generated patch. Older manual copies may lack that marker.

The generated ZIP contains full copies of your winning weather INIs.
Keep it local to this setup. The installer can check plugin names but
cannot recheck the profile, file versions or preset after generation.
To uninstall, disable the generated mod. Close MO2 and remove only the
natural_moon_dalc folder from its plugins directory to remove the tool.

Credits and license
DALC Fix KreatE Preset by Leostevano (Nexus 103052)
KreatE and KonsumE by Kitsuune (KreatE on Nexus 83757)
The tool includes no third-party weather presets, ESPs, textures or DLLs.
Copyright 2026 ParticleTroned. The tool is provided as Python source under
GNU GPL version 3 only, without warranty. See COPYING. The bundled
weather.py retains the MIT license in LICENSE.weather.txt. These terms
do not grant permission to redistribute preset files or other mods.
