import rumps
import threading
import os
import json
import subprocess
import time
import sys
import signal

HOTKEY = "option+space"
CONFIG_DIR = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "VoiceCommander")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")

DEFAULT_CONFIG = {
    "hotkey": "option+space",
    "model": "mlx-community/whisper-tiny",
    "lang": "auto",
    "auto_start_mcp": True,
    "mcp_port": 8765,
    "silence_threshold": 0.02,
    "silence_duration": 1.2,
    "opencode_config_path": os.path.join(
        os.path.expanduser("~"), ".config", "opencode", "opencode.json"
    ),
}


def load_config():
    os.makedirs(CONFIG_DIR, exist_ok=True)
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE) as f:
                return {**DEFAULT_CONFIG, **json.load(f)}
        except:
            pass
    return dict(DEFAULT_CONFIG)


def save_config(cfg):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)


def install_mcp_config():
    cfg = load_config()
    opencode_path = cfg["opencode_config_path"]
    opencode_dir = os.path.dirname(opencode_path)
    os.makedirs(opencode_dir, exist_ok=True)

    mcp_entry = {
        "type": "local",
        "enabled": True,
        "command": sys.executable,
        "args": ["-m", "server"],
        "transport": "stdio",
        "env": {
            "PYTHONPATH": os.path.dirname(os.path.abspath(__file__))
        }
    }

    if os.path.exists(opencode_path):
        try:
            with open(opencode_path) as f:
                existing = json.load(f)
        except:
            existing = {}
        existing.setdefault("mcp", {})["voice-commander"] = mcp_entry
        with open(opencode_path, "w") as f:
            json.dump(existing, f, indent=2)
    else:
        with open(opencode_path, "w") as f:
            json.dump({
                "$schema": "https://opencode.ai/config.json",
                "mcp": {"voice-commander": mcp_entry}
            }, f, indent=2)


class VoiceApp(rumps.App):
    def __init__(self):
        icon_path = os.path.join(os.path.dirname(__file__), "mic_icon.png")
        if not os.path.exists(icon_path):
            icon_path = None
        super().__init__("Voice", icon=icon_path)
        self.config = load_config()
        self.listening = False
        self.mcp_process = None

        self.status_item = rumps.MenuItem("Ready")
        self.listen_item = rumps.MenuItem("🎤 Listen (Option+Space)", callback=self.toggle_listen)
        self.history_item = rumps.MenuItem("📋 Command History", callback=self.show_history)
        self.config_item = rumps.MenuItem("⚙ Settings", callback=self.show_settings)
        self.install_item = rumps.MenuItem("🔗 Install OpenCode MCP", callback=self.do_install)
        self.quit_item = rumps.MenuItem("Quit", callback=self.quit_app)

        self.menu = [
            self.status_item,
            None,
            self.listen_item,
            None,
            self.history_item,
            self.config_item,
            self.install_item,
            None,
            self.quit_item,
        ]
        self.title = "🎤"

        self._start_hotkey_listener()
        if self.config.get("auto_start_mcp"):
            self._start_mcp_server()

    def _start_hotkey_listener(self):
        def listen():
            from pynput import keyboard
            COMBINATION = {keyboard.Key.alt_l, keyboard.Key.space}
            current = set()

            def on_press(key):
                nonlocal current
                current.add(key)
                if all(k in current for k in COMBINATION):
                    self._on_hotkey()

            def on_release(key):
                nonlocal current
                try:
                    current.remove(key)
                except KeyError:
                    pass

            with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
                listener.join()

        t = threading.Thread(target=listen, daemon=True)
        t.start()

    def _on_hotkey(self):
        if not self.listening:
            self.toggle_listen(None)

    def toggle_listen(self, sender):
        if self.listening:
            return
        self.listening = True
        self.listen_item.title = "⏳ Listening..."
        self.status_item.title = "Listening..."
        self.title = "🔴"
        thread = threading.Thread(target=self._capture_and_transcribe, daemon=True)
        thread.start()

    def _capture_and_transcribe(self):
        try:
            from recorder import record_until_silence
            from transcriber import transcribe

            self.status_item.title = "Recording... (speak now)"
            audio_path = record_until_silence()

            if audio_path is None:
                self.status_item.title = "No audio captured (check mic permission)"
                rumps.notification("Voice Commander", "No audio",
                                   "Check microphone permission in System Settings")
                self._reset_after_delay()
                return

            self.status_item.title = "Transcribing..."
            text = transcribe(audio_path)

            if text:
                self.status_item.title = f"Command: {text[:40]}..."
                rumps.notification("Voice Commander", "Command", text)
            else:
                self.status_item.title = "No speech detected"
                rumps.notification("Voice Commander", "No speech",
                                   "Could not detect speech in audio")

        except Exception as e:
            err = str(e)
            self.status_item.title = f"Error: {err[:30]}"
            rumps.notification("Voice Commander", "Error", err[:80])
        finally:
            self.listening = False
            self._reset_after_delay()

    def _reset_after_delay(self):
        time.sleep(2)
        self._reset_ui()

    def _send_to_opencode(self, text):
        self.status_item.title = f"Sending: {text[:30]}..."

    def _reset_ui(self):
        self.listen_item.title = "🎤 Listen (Option+Space)"
        self.status_item.title = "Ready"
        self.title = "🎤"

    def _start_mcp_server(self):
        def run():
            module_path = os.path.dirname(os.path.abspath(__file__))
            env = os.environ.copy()
            env["PYTHONPATH"] = module_path + ":" + env.get("PYTHONPATH", "")
            cmd = [sys.executable, "-m", "server"]
            self.mcp_process = subprocess.Popen(
                cmd, cwd=module_path, env=env,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )

        t = threading.Thread(target=run, daemon=True)
        t.start()

    def show_history(self, sender):
        import datetime
        history_file = os.path.join(CONFIG_DIR, "commands.json")
        entries = []
        if os.path.exists(history_file):
            try:
                with open(history_file) as f:
                    entries = json.load(f)
            except:
                pass
        if not entries:
            rumps.alert("Command History", "No commands yet.")
            return
        recent = entries[-20:]
        lines = []
        for e in reversed(recent):
            ts = e.get("timestamp", "")[:16]
            txt = e.get("text", "")
            lines.append(f"  {ts}  {txt}")
        msg = "\n".join(lines)
        rumps.alert(f"Recent Commands ({len(recent)})", msg)

    def show_settings(self, sender):
        cfg = load_config()
        resp = rumps.Window(
            title="Voice Commander Settings",
            message="Settings (edit as needed):",
            default_text=json.dumps(cfg, indent=2),
            dimensions=(400, 300),
        ).run()
        if resp.clicked:
            try:
                new_cfg = json.loads(resp.text)
                save_config(new_cfg)
                self.config = new_cfg
                rumps.notification("Voice Commander", "Settings", "Saved")
            except json.JSONDecodeError:
                rumps.alert("Invalid JSON")

    def do_install(self, sender):
        install_mcp_config()
        rumps.notification("Voice Commander", "MCP Installed",
                           "OpenCode MCP config added. Restart OpenCode.")

    def quit_app(self, sender):
        if self.mcp_process:
            self.mcp_process.terminate()
        rumps.quit_application()


if __name__ == "__main__":
    install_mcp_config()
    VoiceApp().run()
