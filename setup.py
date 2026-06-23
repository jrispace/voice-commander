from setuptools import setup

APP = ["voice_app.py"]
DATA_FILES = ["mic_icon.png", "recorder.py", "transcriber.py", "server.py", "__init__.py"]
OPTIONS = {
    "argv_emulation": False,
    "iconfile": "favicon.icns",
    "plist": {
        "CFBundleName": "VoiceCommander",
        "CFBundleDisplayName": "Voice Commander",
        "CFBundleIdentifier": "com.jrispace.voicecommander",
        "CFBundleShortVersionString": "1.0",
        "LSUIElement": True,
        "NSMicrophoneUsageDescription": "Voice Commander needs microphone access to capture voice commands.",
        "NSSpeechRecognitionUsageDescription": "Voice Commander needs speech recognition to transcribe voice commands.",
        "NSHighResolutionCapable": True,
    },
    "packages": ["rumps", "sounddevice", "numpy", "pynput"],
    "includes": ["recorder", "transcriber", "server", "mcp"],
}

setup(
    app=APP,
    data_files=DATA_FILES,
    options={"py2app": OPTIONS},
    setup_requires=["py2app"],
)
