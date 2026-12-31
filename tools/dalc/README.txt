Natural Moon Colors • DALC Compatibility for MO2 2.5
Optional tool 1.0.0 for the public Azurite III - Natural Moon Colors 2.2.4 release

The main mod works independently. Use this extra tool only if a KreatE
weather preset applied by KonsumE or KreatE overrides night moon colours.
It targets loose, UTF-8 weather INIs with matching editor names and IDs.

Install the tool once
Close MO2 and extract the tool ZIP alongside ModOrganizer.exe. The result
should be plugins/natural_moon_dalc/__init__.py. Start MO2 with Python
plugins enabled. The tool ZIP belongs to MO2, not the game's Data folder.

Build for the current profile
1. Enable the main ESP, its masters, the loader and the original preset.
   Disable previous generated patches, including Synergy Local 2.
2. Select Tools > Natural Moon Colors - DALC Compatibility.
3. Review the preset, variant and weather count. Choose Install in MO2,
   or Save ZIP to create an ordinary mod archive for this profile.
4. Enable the generated mod after the preset and its edits in MO2's
   left pane. Check that the generated weather INIs win any conflicts.
   Files in Overwrite have higher priority. There is no new ESP.

The tool uses the winning KreatE/UserSettings.ini and the active preset's
Weathers folder. It only edits [Colors] MoonGlareNight for matching
exterior weather records in the installed public ESP. Each file retains
its own approximate brightness. Zero remains zero. For weather dimmed by
Hide Those Moons 2.0, the selected plugin caps the brightness and keeps
hidden weather at zero, even when the main ESP needs no override for it.
The True Storms Main and Skip choices leave all 18 shared records alone.
The tool never changes interior templates, daytime colours or textures.
The generated patch includes one inert marker so a second run can detect it.

After changing a preset, weather setup or main mod variant, disable the
generated mod, rebuild and replace that generated mod. Never merge with
the preset or the main mod. If no patch is needed, leave old output off.
Generated archives contain full copies of your own winning INIs. Keep
them local to that setup. Only the tool ZIP is intended for distribution.

To uninstall, disable the generated mod. To remove the tool, close MO2
and remove only the natural_moon_dalc folder from its plugins directory.

Credits
DALC Fix KreatE Preset by Leostevano (Nexus 103052)
KreatE and KonsumE by Kitsuune (KreatE on Nexus 83757)
The tool includes no third-party weather presets, ESPs, textures or DLLs.
