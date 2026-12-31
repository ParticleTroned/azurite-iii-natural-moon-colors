# SPDX-License-Identifier: GPL-3.0-only
"""On-demand MO2 command. Importing the plug-in never changes a profile."""

import hashlib
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile, TemporaryDirectory

import mobase
from PyQt6.QtCore import QByteArray, QStandardPaths, Qt
from PyQt6.QtGui import QIcon, QTextCursor, QTextDocument
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QFileDialog, QMessageBox, QTextBrowser, QVBoxLayout

from .engine import DATA, TITLE, Unneeded, plan
from .weather import verified_bytes

HELP_LABEL = "Help / How to Use"
MAX_GUIDE_BYTES = 64 * 1024


class GuideView(QTextBrowser):
    """Render the local instructions without fetching Markdown resources."""

    def loadResource(self, resource_type, url):
        # Disabling link clicks alone still lets Qt request inline images.
        return QByteArray()

    def showEvent(self, event):
        super().showEvent(event)
        self.moveCursor(QTextCursor.MoveOperation.Start)
        self.verticalScrollBar().setValue(0)


def read_guide():
    """Only parse the bounded guide shipped with this build."""
    path = Path(__file__).with_name("README.txt")
    raw = verified_bytes(path, MAX_GUIDE_BYTES, DATA.get("guide_sha256", ""))
    guide = raw.decode("utf-8-sig")
    if not guide.strip() or "\x00" in guide:
        raise ValueError("Invalid guide")
    return guide


def help_dialog(parent):
    try:
        guide = read_guide()
    except (OSError, ValueError):
        return QMessageBox(
            QMessageBox.Icon.Warning, TITLE,
            "The bundled README.txt is missing, damaged or from a different build. "
            "Close MO2 and extract the complete tool ZIP alongside ModOrganizer.exe again.",
            QMessageBox.StandardButton.Close, parent)

    dialog = QDialog(parent)
    dialog.setWindowTitle(f"{TITLE} {DATA['version']} - {HELP_LABEL}")
    layout = QVBoxLayout(dialog)
    view = GuideView(dialog)
    view.setOpenLinks(False)
    view.document().setMarkdown(guide, QTextDocument.MarkdownFeature.MarkdownNoHTML)
    layout.addWidget(view)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, dialog)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    screen = parent.screen()
    if screen:
        area = screen.availableGeometry()
        dialog.resize(min(700, area.width() * 9 // 10), min(600, area.height() * 4 // 5))
    return dialog


def exec_with_help(box, dismiss):
    """Reuse one lazily created help window for the lifetime of this prompt."""
    help_button = box.addButton(HELP_LABEL, QMessageBox.ButtonRole.HelpRole)
    box.setDefaultButton(dismiss)
    box.setEscapeButton(dismiss)
    guide = None
    try:
        # QMessageBox closes on every button, including HelpRole.
        while True:
            box.exec()
            choice = box.clickedButton()
            if choice != help_button:
                return choice
            if guide is None:
                guide = help_dialog(box)
            guide.exec()
    finally:
        box.deleteLater()


def output_name(profile):
    label = re.sub(r"[^a-zA-Z0-9 _-]", "_", profile).strip()
    if not label or len(label) > 30 or label != profile:
        label = f"{label[:22]}-{hashlib.sha256(profile.encode()).hexdigest()[:8]}"
    return f"{TITLE} - {label}"


def save_new(target, data):
    """Make only a complete archive visible, without replacing an existing ZIP."""
    try:
        with NamedTemporaryFile(dir=target.parent, delete_on_close=False) as temp:
            temp.write(data)
            temp.close()
            # On Windows rename fails if the destination already exists.
            if os.name == "nt":
                os.rename(temp.name, target)
            else:
                os.link(temp.name, target)
    except FileExistsError as exc:
        raise FileExistsError("Choose a new ZIP filename. Existing files are left untouched.") from exc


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
        return "ParticleTroned"

    def description(self):
        return "Build an optional night colour patch from the current profile's KreatE preset."

    def version(self):
        return mobase.VersionInfo(DATA["version"])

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
            return
        except Unneeded as error:
            icon, message = QMessageBox.Icon.Information, str(error)
        except Exception as error:
            icon = QMessageBox.Icon.Critical
            message = f"Could not finish the DALC patch.\n\n{error}"

        notice = QMessageBox(self.parent)
        notice.setWindowTitle(TITLE)
        notice.setIcon(icon)
        notice.setTextFormat(Qt.TextFormat.PlainText)
        notice.setText(message)
        exec_with_help(notice, notice.addButton(QMessageBox.StandardButton.Close))

    def preview(self, profile):
        if self.mo.profileName() != profile:
            raise ValueError("The profile changed. Run the tool again.")
        plugins = self.mo.pluginList()
        return plan(self.mo.resolvePath,
                    lambda key: plugins.state(key) == mobase.PluginState.ACTIVE,
                    plugins.priority, self.mo.overwritePath())

    def build(self):
        profile = self.mo.profileName()
        result = self.preview(profile)
        name = output_name(profile)
        confirm = QMessageBox(self.parent)
        confirm.setWindowTitle(TITLE)
        confirm.setTextFormat(Qt.TextFormat.PlainText)
        confirm.setText(f"{profile}\n{result.preset}  /  {result.variant}\n\n"
                        f"Change MoonGlareNight in {len(result.files)} of {result.matched} "
                        "matching exterior weather files?")
        caution = "" if result.preset.casefold() == "dalc fix" else (
            "This is a custom preset. Continue only if you intend to neutralize its night moon colors.\n\n")
        confirm.setInformativeText(
            caution + "Use this patch only with this profile and preset. Disable older DALC moon patches "
            "before building. Keep the original preset and Natural Moon Colors enabled.\n\n"
            "When rebuilding, replace only the previous generated mod. Do not merge.")
        install = confirm.addButton("Install in MO2", QMessageBox.ButtonRole.AcceptRole)
        save = confirm.addButton("Save ZIP", QMessageBox.ButtonRole.ActionRole)
        cancel = confirm.addButton(QMessageBox.StandardButton.Cancel)
        choice = exec_with_help(confirm, cancel)
        if choice not in (install, save):
            return
        if choice == save:
            folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
            path, _ = QFileDialog.getSaveFileName(
                self.parent, TITLE, str(Path(folder) / (name + ".zip")), "ZIP files (*.zip)",
                options=QFileDialog.Option.DontConfirmOverwrite)
            if not path:
                return
            target = Path(path)
            if target.suffix.lower() != ".zip":
                target = Path(path + ".zip")

        # Modal dialogs can yield control to MO2 or an external preset editor.
        if self.preview(profile) != result:
            raise ValueError("The weather setup changed. Review it again before generating the patch.")
        data = result.archive(name)
        if choice == save:
            save_new(target, data)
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
