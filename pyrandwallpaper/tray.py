import sys
import subprocess
import os
import json
import hashlib
import threading
from PyQt6.QtWidgets import (
    QApplication, QSystemTrayIcon, QMenu, QInputDialog, QMessageBox
)
from PyQt6.QtGui import QIcon, QAction
from PyQt6.QtCore import QTimer, QDir, QLockFile

if getattr(sys, "_MEIPASS", False):
    base_path = sys._MEIPASS
else:
    base_path = os.path.dirname(os.path.abspath(__file__))

ICON_PATH = os.path.join(base_path, "icon.png")
DEFAULT_INTERVAL_MIN = 3

CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".config", "caelestia")
CONFIG_PATH = os.path.join(CONFIG_DIR, "settings.json")
WALLPAPER_DIR = os.path.join(os.path.expanduser("~"), "Pictures", "Wallpapers")
DB_PATH = os.path.join(CONFIG_DIR, "wallpapers.json")

class WallpaperTrayApp:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)

        self.current_interval_min, self.mode = self.load_config()
        self.current_interval = self.current_interval_min * 60 * 1000
        self.remaining_ms = self.current_interval

        self.mode = getattr(self, "mode", "both")

        self.tray = QSystemTrayIcon(QIcon(ICON_PATH))
        self.tray.setToolTip("Caelestia Wallpaper Automation")

        self.timer = QTimer()
        self.timer.timeout.connect(self.update_countdown)
        self.timer.setInterval(1000)

        self.db_timer = QTimer()
        self.db_timer.timeout.connect(self.update_wallpaper_db)
        self.db_timer.start(60000)

        self._create_menu()
        threading.Thread(target=self.update_wallpaper_db, daemon=True).start()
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
        self.menu.addMenu(self._create_mode_menu())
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
    
        config = {
            "minutes": DEFAULT_INTERVAL_MIN,
            "mode": "both",
        }
    
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r") as file:
                    saved = json.load(file)
                    config.update(saved)
            except Exception as e:
                print(f"Error loading config: {e}")
    
        return config["minutes"], config["mode"]

    def save_config(self, minutes=None, mode=None):
        config = {
            "minutes": self.current_interval_min,
            "mode": self.mode,
        }
        try:
             with open(CONFIG_PATH, "w") as file:
                json.dump(config, file)
        except Exception as e:
            print(f"Error saving config: {e}")

    def apply_preset_state(self):
        for mode in self.mode_actions:
            is_current = mode == self.mode
            self.mode_actions[mode].setChecked(is_current)
            self.mode_actions[mode].setEnabled(not is_current)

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
        self.update_wallpaper_db()
        db = self.load_wallpaper_db()

        if not db:
            self._notify("No wallpapers detected.")
            return

        if self.mode == "both":
            subprocess.Popen(["caelestia", "wallpaper", "-r", WALLPAPER_DIR])
            return

        filtered = [w for w in db if w["mode"] == self.mode]
        if not filtered:
            self._notify(f"No {self.mode} wallpapers found. Switching to Both.")
            self.set_mode("both")
            return

        choice = filtered[int(os.urandom(1)[0]) % len(filtered)]
        path = os.path.join(WALLPAPER_DIR, choice["pathname"])
        subprocess.Popen(["caelestia", "wallpaper", "-f", path])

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

    def _create_mode_menu(self):
        self.mode_menu = QMenu("Mode", self.menu)
        self.mode_actions = {}

        modes = ["dark", "light", "both"]
        for mode in modes:
            action = QAction(mode.capitalize(), self.menu, checkable=True)
            action.triggered.connect(lambda _, m=mode: self.set_mode(m))
            self.mode_menu.addAction(action)
            self.mode_actions[mode] = action

        return self.mode_menu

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

    def set_mode(self, mode):
        db = self.load_wallpaper_db()
        filtered = [w for w in db if w["mode"] == mode]

        if mode != "both" and not filtered:
            self.mode_actions[mode].setEnabled(False)

            self.mode = "both"
            self.mode_actions["both"].setChecked(True)
            self.mode_actions["both"].setEnabled(False)

            self.save_config()
            self._notify(f"No {mode} wallpapers available. Switching to Both.")
            return

        self.mode = mode
        self.save_config()

        for m, action in self.mode_actions.items():
            action.setChecked(m == mode)
            action.setEnabled(m != mode)

        self._notify(f"Mode set to {mode.capitalize()}")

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
        
    def update_wallpaper_db(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        old_db = self.load_wallpaper_db()
        old_map = {item["pathname"]: item for item in old_db}

        wallpapers = []

        if not os.path.exists(WALLPAPER_DIR):
            return

        for filename in os.listdir(WALLPAPER_DIR):
            filepath = os.path.join(WALLPAPER_DIR, filename)
            if not os.path.isfile(filepath):
                continue

            with open(filepath, "rb") as f:
                file_hash = hashlib.md5(f.read()).hexdigest()
            cached = old_map.get(filename)

            if cached and cached.get("hash") == file_hash:
                wallpapers.append(cached)
                continue

            result = subprocess.run(
                ["caelestia", "wallpaper", "--print", filepath],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=2
            )

            try:
                data = json.loads(result.stdout)
                mode = data.get("mode", "both")
            except:
                mode = "both"

            wallpapers.append({
                "pathname": filename,
                "mode": mode,
                "hash": file_hash
            })

        with open(DB_PATH, "w") as f:
            json.dump(wallpapers, f, indent=2)

    def load_wallpaper_db(self):
        if os.path.exists(DB_PATH):
            try:
                with open(DB_PATH, "r") as f:
                    return json.load(f)
            except:
                return []
        return []

    def open_wallpaper_folder(self):
        path = WALLPAPER_DIR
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
