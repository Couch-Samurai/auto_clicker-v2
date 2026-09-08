# Quick Setup
pip install customtkinter pyautogui pynput pillow

Save the code above as auto_clicker.py

Run it:

Using: PowerShell
Type: python auto_clicker.py

The script is ready to use. Let me know if you want any changes or additional features!

# Recommended Workflow

- Position your mouse where you want a click → press `
- Repeat for all needed points
- Double-click any entry to change name or click type
- Set loop interval (minutes) and delay between clicks
- Click START (or press F9)
- Use PAUSE / RESUME as needed
- Save your list so you can reload it later

# How the Profile System Works

| Action            | What it Does                                              |
| ----------------- | --------------------------------------------------------- |
| Profile dropdown  | Switch between profiles (auto-saves the previous one)     |
| New               | Creates a fresh empty profile                             |
| Save              | Manually saves the current profile                        |
| Rename            | Renames the current profile                               |
| Delete            | Deletes the current profile (Default cannot be deleted)   |
| Export            | Share profiles with colleagues as .json files             |
| Import            | Share profiles with colleagues as .json files             |

# Delay
- Default delay between locations is now 1.0 second
- You can still change it anytime in the UI

# Hotkeys Summary

| Hotkey                   | Action                                     |
| ------------------------ | -------------------------------------------|
| Alt + 1–5                | Username                                   |
| Shift + Alt + 1–5        | Password                                   |
| Ctrl + Shift + Alt + 1–5 | Full login                                 |
| `                        | Capture mouse position                     |
| F9                       | Start / Pause clickerEscEmergency stop     |
| ------------------------ | -------------------------------------------|