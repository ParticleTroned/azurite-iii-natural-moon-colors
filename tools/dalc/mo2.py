"""On-demand MO2 command. Importing the plug-in never changes a profile."""

import hashlib
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import mobase
from PyQt6.QtCore import QStandardPaths, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QFileDialog, QMessageBox

from .engine import TITLE, Unneeded, plan


def output_name(profile):
    label = re.sub(r"[^a-zA-Z0-9 _-]", "_", profile).strip()
    if not label or len(label) > 30 or label != profile:
        label = f"{label[:22]}-{hashlib.sha256(profile.encode()).hexdigest()[:8]}"
    return f"{TITLE} - {label}"


class MoonTool(mobase.IPluginTool):
    def __init__(self):
        super().__init__()
        self.parent = None
        self.mo = None

    def init(self, organizer):
        self.mo = organizer
        return True

    def name(self):
        return TITLE

    def localizedName(self):
        return TITLE

    def author(self):
        return "Azurite III - Natural Moon Colors"

    def description(self):
        return "Build an optional night colour patch from the current profile's KreatE preset."

    def version(self):
        return mobase.VersionInfo(1, 0, 0, 0)

    def settings(self):
        return []

    def displayName(self):
        return TITLE

    def tooltip(self):
        return self.description()

    def icon(self):
        return QIcon()

    def setParentWidget(self, parent):
        self.parent = parent

    def display(self):
        try:
            self.build()
        except Unneeded as error:
            QMessageBox.information(self.parent, TITLE, str(error))
        except Exception as error:
            QMessageBox.critical(self.parent, TITLE, f"Could not finish the DALC patch.\n\n{error}")

    def build(self):
        profile = self.mo.profileName()
        plugins = self.mo.pluginList()
        result = plan(self.mo.resolvePath, lambda key: plugins.state(key) == mobase.PluginState.ACTIVE)
        name = output_name(profile)
        confirm = QMessageBox(self.parent)
        confirm.setWindowTitle(TITLE)
        confirm.setTextFormat(Qt.TextFormat.PlainText)
        confirm.setText(f"{profile}\n{result.preset}  /  {result.variant}\n\n"
                        f"Change MoonGlareNight in {len(result.files)} of {result.matched} "
                        "matching exterior weather files?")
        confirm.setInformativeText(
            "Use this patch only with this profile and preset. Disable older DALC moon patches "
            "before building. Keep the original preset and Natural Moon Colors enabled.\n\n"
            "When rebuilding, replace only the previous generated mod. Do not merge.")
        install = confirm.addButton("Install in MO2", QMessageBox.ButtonRole.AcceptRole)
        save = confirm.addButton("Save ZIP", QMessageBox.ButtonRole.ActionRole)
        confirm.addButton(QMessageBox.StandardButton.Cancel)
        confirm.setDefaultButton(install)
        confirm.exec()
        choice = confirm.clickedButton()
        if choice not in (install, save):
            return
        if self.mo.profileName() != profile:
            raise ValueError("The profile changed. Run the tool again.")
        data = result.archive(name)
        if choice == save:
            folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
            path, _ = QFileDialog.getSaveFileName(
                self.parent, TITLE, str(Path(folder) / (name + ".zip")), "ZIP files (*.zip)")
            if not path:
                return
            target = Path(path)
            if target.suffix.lower() != ".zip":
                target = Path(path + ".zip")
            if target.exists():
                raise FileExistsError("Choose a new ZIP filename. Existing files are left untouched.")
            with target.open("xb") as stream:
                stream.write(data)
            QMessageBox.information(self.parent, TITLE, f"Saved {target}\nInstall this ZIP as a separate mod.")
            return
        with TemporaryDirectory(prefix="az-moon-") as folder:
            target = Path(folder) / (name + ".zip")
            target.write_bytes(data)
            if self.mo.installMod(str(target), name) is None:
                return
        QMessageBox.information(
            self.parent, TITLE, "Enable the generated mod below all mods supplying the active "
            "preset in the left pane. It must win the weather INI conflicts. No new ESP is required.")


def createPlugin():
    return MoonTool()
