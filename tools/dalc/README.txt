# Natural Moon Colors • DALC Compatibility

Optional MO2 tool 1.1.0 for **Azurite III - Natural Moon Colors 2.2.4**

Use this tool if KonsumE or KreatE applies a weather preset that overrides
night moon colors. The main mod also works on its own. Reading this guide
doesn't change your profile. Choose **Close** or press **Esc** to return.

## Build a patch for this profile

1. Enable the main ESP, its masters, the loader and the original preset.
   Disable previous generated patches, including older Local 2 copies.
   Move weather edits out of MO2 Overwrite into a separate mod first.
2. Open **Tools > Natural Moon Colors - DALC Compatibility**. Check the
   profile, preset, ESP variant and weather count. For a custom preset,
   continue only if you want to neutralize its night moon tint.
3. Choose **Install in MO2** to start installation now. Alternatively,
   choose **Save ZIP** and pick an unused filename. Install that ZIP in
   MO2 as a separate mod for this profile.
4. Enable the generated mod **below the preset and its edits** in MO2's
   left pane. Check that the generated weather INIs win any conflicts.
   Keep the main ESP active after the weather masters. No new ESP is needed.

## If you can't build a patch

- **No changes needed** means you can leave any old generated patch off.
- **No matching files** means you should check the active preset in
  `KreatE/UserSettings.ini`. The tool reads loose UTF-8 weather INIs.
- **Missing or conflicting plugins** means you should check the 2.2.4
  exterior ESP and its install options. Match active Sunsets, Hide Those
  Moons and Dragons Change Weather 2 plugins. The tool checks the actual
  Burjak Main or Fusion v1 file when the selected ESP requires it.
  For unsupported storm combinations, use the main installer's Skip option
  when available. Resolve missing masters before starting the game.

## When to rebuild

After changing profiles, presets, weather mods or ESP variants, disable
the old generated mod, rebuild and replace only that generated mod.
**Never merge it with the original preset or main mod.** A marker detects
an active generated patch. Older manual copies may lack that marker.

The generated ZIP contains full copies of your winning weather INIs.
Keep it local to this setup. The installer can check plugin names but
cannot recheck the profile, file versions or preset after generation.

## What changes

The tool copies matching exterior weather INIs into a separate mod and
changes only `[Colors] MoonGlareNight`. It matches weather names and IDs
and leaves the original files untouched. Each weather retains its
approximate brightness. Zero stays zero. Hide Those Moons 2.0 caps
dimmed weather and keeps hidden weather at zero, even when the ESP omits a
hidden record. Burjak Main and Skip leave all 18 shared storm and fog
records alone. Interiors, daytime colors and moon textures stay unchanged.

## Install or remove the tool

Close MO2 and extract the tool ZIP alongside `ModOrganizer.exe`. Check for
`plugins/natural_moon_dalc/__init__.py`. Start MO2 with Python plugins
enabled. This build targets MO2 2.5.2 with Python 3.12 and PyQt6.
Keep the tool ZIP out of the game's Data folder. Choose **Help / How to Use**
on the opening dialog or a setup message to read this guide in MO2.

To uninstall, disable the generated mod. Close MO2 and remove only the
`natural_moon_dalc` folder from its plugins directory to remove the tool.

## Credits and license

- DALC Fix KreatE Preset by Leostevano (Nexus 103052)
- KreatE and KonsumE by Kitsuune (KreatE on Nexus 83757)

The tool includes no third-party weather presets, ESPs, textures or DLLs.
Copyright 2026 ParticleTroned. The tool is provided as Python source under
GNU GPL version 3 only, without warranty. See COPYING. The bundled
weather.py retains the MIT license in LICENSE.weather.txt. These terms
do not grant permission to redistribute preset files or other mods.
