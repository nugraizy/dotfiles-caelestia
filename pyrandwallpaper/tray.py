import sys
import subprocess
import os
import json
from PyQt6.QtWidgets import (
    QApplication, QSystemTrayIcon, QMenu, QInputDialog, QMessageBox
)
from PyQt6.QtGui import QIcon, QAction
from PyQt6.QtCore import QTimer, QDir, QLockFile, Qt

if getattr(sys, "_MEIPASS", False):
    base_path = sys._MEIPASS
else:
    base_path = os.path.dirname(os.path.abspath(__file__))

ICON_PATH = os.path.join(base_path, "icon.png")
DEFAULT_INTERVAL_MIN = 3

CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".config", "caelestia")
CONFIG_PATH = os.path.join(CONFIG_DIR, "settings.json")


class WallpaperTrayApp:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)

        self.current_interval_min = self.load_config()
        self.current_interval = self.current_interval_min * 60 * 1000
        self.remaining_ms = self.current_interval

        self.tray = QSystemTrayIcon(QIcon(ICON_PATH))
        self.tray.setToolTip("Caelestia Wallpaper Automation")

        self.timer = QTimer()
        self.timer.timeout.connect(self.update_countdown)
        self.timer.setInterval(1000)

        self._create_menu()
        self.apply_preset_state()
        self.start_timer(initial=True)

        self.tray.show()

    def _create_menu(self):
        self.menu = QMenu()

        self.title_action = QAction("", self.menu)
        self.title_action.setEnabled(False)
        self.menu.addAction(self.title_action)

        self.open_folder_action = QAction("Open Wallpaper Folder", self.menu)
        self.open_folder_action.triggered.connect(self.open_wallpaper_folder)
        self.menu.addAction(self.open_folder_action)
        self.menu.addSeparator()

        self.start_action = QAction("Start", self.menu)
        self.start_action.triggered.connect(lambda: self.start_timer(True))
        self.menu.addAction(self.start_action)

        self.stop_action = QAction("Stop", self.menu)
        self.stop_action.setEnabled(True)
        self.stop_action.triggered.connect(self.stop_timer)
        self.menu.addAction(self.stop_action)

        self.menu.addMenu(self._create_timer_menu())
        self.menu.addSeparator()

        self.about_action = QAction("About", self.menu)
        self.about_action.triggered.connect(self.show_about)
        self.menu.addAction(self.about_action)

        self.quit_action = QAction("Quit", self.menu)
        self.quit_action.triggered.connect(self.quit)
        self.menu.addAction(self.quit_action)

        self.tray.setContextMenu(self.menu)

    def _create_timer_menu(self):
        self.timer_menu = QMenu("Set Timer", self.menu)
        self.timer_actions = []

        presets = [1, 3, 5, 10]
        for minutes in presets:
            action = QAction(f"{minutes} min", self.menu, checkable=True)
            action.triggered.connect(lambda _, m=minutes: self.set_timer(m))
            self.timer_menu.addAction(action)
            self.timer_actions.append(action)

        self.timer_menu.addSeparator()
        custom_action = QAction("Custom…", self.menu)
        custom_action.triggered.connect(self.set_custom_timer)
        self.timer_menu.addAction(custom_action)
        return self.timer_menu

    def load_config(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        if not os.path.exists(CONFIG_PATH):
            self.save_config(DEFAULT_INTERVAL_MIN)
            return DEFAULT_INTERVAL_MIN

        try:
            with open(CONFIG_PATH, "r") as file:
                data = json.load(file)
                return data.get("minutes", DEFAULT_INTERVAL_MIN)
        except:
            return DEFAULT_INTERVAL_MIN

    def save_config(self, minutes):
        with open(CONFIG_PATH, "w") as file:
            json.dump({"minutes": minutes}, file)

    def apply_preset_state(self):
        for action in self.timer_actions:
            minutes = int(action.text().split()[0])
            is_current = minutes == self.current_interval_min
            action.setChecked(is_current)
            action.setEnabled(not is_current)

    def update_countdown(self):
        self.remaining_ms -= 1000
        if self.remaining_ms <= 0:
            self.run_wallpaper()
            self.remaining_ms = self.current_interval

        mins = self.remaining_ms // 60000
        secs = (self.remaining_ms % 60000) // 1000
        self.title_action.setText(f"Time Left: {mins:02d}:{secs:02d}")

    def run_wallpaper(self):
        subprocess.Popen(["caelestia", "wallpaper", "-r"])

    def start_timer(self, initial=False):
        self.remaining_ms = self.current_interval
        self.timer.start()
        self._update_timer_state(True)
        if not initial:
            self._notify("Wallpaper timer started")

    def stop_timer(self):
        self.timer.stop()
        self.title_action.setText("Stopped")
        self._update_timer_state(False)
        self._notify("Wallpaper timer stopped")

    def _update_timer_state(self, running):
        self.start_action.setEnabled(not running)
        self.stop_action.setEnabled(running)

    def set_timer(self, minutes):
        self.current_interval_min = minutes
        self.current_interval = minutes * 60 * 1000
        self.save_config(minutes)
        self.apply_preset_state()
        if self.timer.isActive():
            self.start_timer(False)
        self._notify(f"Timer set to {minutes} min")

    def set_custom_timer(self):
        minutes, ok = QInputDialog.getInt(None, "Custom Timer", "Minutes:", 5, 1, 120)
        if not ok:
            return
        self.current_interval_min = minutes
        self.current_interval = minutes * 60 * 1000
        self.save_config(minutes)

        for action in self.timer_actions:
            action.setChecked(False)
            action.setEnabled(True)

        if self.timer.isActive():
            self.start_timer(False)
        self._notify(f"Custom timer set to {minutes} min")

    def show_about(self):
        msg = QMessageBox()
        msg.setWindowTitle("About Caelestia")
        msg.setText(
            "Caelestia Wallpaper Automation\n"
            "Version: 1.0.0\n"
            "Author: Aestherix\n\n"
            "Automatically changes your wallpaper every few minutes."
        )
        msg.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg.setIcon(QMessageBox.Icon.Information)
        msg.exec()

    def open_wallpaper_folder(self):
        path = os.path.join(os.path.expanduser("~"), "Pictures", "Wallpapers")
        subprocess.Popen(["gio", "open", path])

    def quit(self):
        self.timer.stop()
        self.app.quit()

    def _notify(self, message):
        self.tray.showMessage(
            "Caelestia",
            message,
            QSystemTrayIcon.MessageIcon.Information,
            2000,
        )

    def run(self):
        sys.exit(self.app.exec())


if __name__ == "__main__":
    lockfile_path = QDir.tempPath() + "/tray_wallpaper_timer.lock"
    lockfile = QLockFile(lockfile_path)

    if not lockfile.tryLock():
        print("Already running. Exiting.")
        sys.exit(0)

    WallpaperTrayApp().run()
