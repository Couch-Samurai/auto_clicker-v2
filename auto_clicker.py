import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, filedialog, simpledialog
import pyautogui
import json
import threading
import time
import webbrowser
from pynput import keyboard
from pynput.keyboard import Key, KeyCode, Listener, Controller as KeyboardController
import os
from datetime import datetime
from pathlib import Path
import shutil

# ---------------- Configuration ----------------
DEFAULT_WEBSITES = [
    "https://www.google.com",
    "https://www.youtube.com",
    "https://www.github.com",
    "https://www.reddit.com",
    "https://www.wikipedia.org"
]

HOTKEY_CAPTURE = "`"

PROFILES_DIR = Path(__file__).parent / "profiles"
PROFILES_DIR.mkdir(exist_ok=True)

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.05

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

kb = KeyboardController()


class AutoClickerApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Auto Clicker Pro")
        self.geometry("860x820")
        self.minsize(780, 740)

        self.locations = []
        self.websites = DEFAULT_WEBSITES.copy()
        self.credentials = self._empty_credentials()
        self.current_profile = "Default"

        self.is_running = False
        self.is_paused = False
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()
        self.pause_event.set()
        self.clicker_thread = None

        self.pressed_keys = set()
        self.listener = None

        self._build_ui()
        self._load_profile_list()
        self._load_profile("Default")
        self._start_hotkey_listener()
        self.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.after(200, self._update_status_loop)

    def _empty_credentials(self):
        return [{"label": f"Slot {i+1}", "username": "", "password": ""} for i in range(5)]

    def _build_ui(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=15, pady=(12, 4))
        ctk.CTkLabel(top, text="Auto Clicker Pro", font=ctk.CTkFont(size=22, weight="bold")).pack(side="left")
        self.always_on_top_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(top, text="Always on Top", variable=self.always_on_top_var,
                        command=self.toggle_always_on_top).pack(side="right", padx=8)

        # Profile bar
        prof = ctk.CTkFrame(self)
        prof.pack(fill="x", padx=15, pady=4)
        ctk.CTkLabel(prof, text="Profile:", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left", padx=(8, 4))
        self.profile_var = ctk.StringVar(value="Default")
        self.profile_menu = ctk.CTkOptionMenu(prof, variable=self.profile_var, values=["Default"],
                                              command=self.on_profile_change, width=170)
        self.profile_menu.pack(side="left", padx=3)
        for txt, cmd in [("New", self.new_profile), ("Save", self.save_current_profile), ("Rename", self.rename_profile)]:
            ctk.CTkButton(prof, text=txt, width=65, command=cmd).pack(side="left", padx=2)
        ctk.CTkButton(prof, text="Delete", width=65, fg_color="#c0392b", hover_color="#e74c3c",
                      command=self.delete_profile).pack(side="left", padx=2)

        # Locations
        loc_frame = ctk.CTkFrame(self)
        loc_frame.pack(fill="both", expand=True, padx=15, pady=6)
        header = ctk.CTkFrame(loc_frame, fg_color="transparent")
        header.pack(fill="x", padx=8, pady=(8, 4))
        ctk.CTkLabel(header, text="Stored Locations", font=ctk.CTkFont(size=15, weight="bold")).pack(side="left")
        btns = ctk.CTkFrame(header, fg_color="transparent")
        btns.pack(side="right")
        ctk.CTkButton(btns, text="+ Add", width=65, command=self.add_location_dialog).pack(side="left", padx=2)
        ctk.CTkButton(btns, text="Edit", width=65, command=self.edit_location).pack(side="left", padx=2)
        ctk.CTkButton(btns, text="Remove", width=65, fg_color="#c0392b", hover_color="#e74c3c",
                      command=self.remove_location).pack(side="left", padx=2)
        ctk.CTkButton(btns, text="Clear", width=65, fg_color="#7f8c8d", command=self.clear_locations).pack(side="left", padx=2)

        list_c = ctk.CTkFrame(loc_frame)
        list_c.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.location_listbox = tk.Listbox(list_c, bg="#2b2b2b", fg="white", selectbackground="#1f6aa5",
                                           font=("Segoe UI", 11), relief="flat", highlightthickness=0, activestyle="none")
        self.location_listbox.pack(side="left", fill="both", expand=True)
        sb = ctk.CTkScrollbar(list_c, command=self.location_listbox.yview)
        sb.pack(side="right", fill="y")
        self.location_listbox.configure(yscrollcommand=sb.set)
        self.location_listbox.bind("<Double-Button-1>", lambda e: self.edit_location())

        # Controls
        ctrl = ctk.CTkFrame(self)
        ctrl.pack(fill="x", padx=15, pady=4)

        row1 = ctk.CTkFrame(ctrl, fg_color="transparent")
        row1.pack(fill="x", padx=8, pady=6)
        ctk.CTkLabel(row1, text="Loop every:").pack(side="left")
        self.interval_var = ctk.StringVar(value="5")
        ctk.CTkOptionMenu(row1, values=["1","2","3","4","5","6","7","8","9","10","15","30"],
                          variable=self.interval_var, width=65).pack(side="left", padx=4)
        ctk.CTkLabel(row1, text="min").pack(side="left")
        ctk.CTkLabel(row1, text="    Delay between locations:").pack(side="left", padx=(12, 0))
        self.delay_var = ctk.StringVar(value="1.0")
        ctk.CTkEntry(row1, textvariable=self.delay_var, width=60).pack(side="left", padx=4)
        ctk.CTkLabel(row1, text="sec").pack(side="left")

        row2 = ctk.CTkFrame(ctrl, fg_color="transparent")
        row2.pack(fill="x", padx=8, pady=4)
        self.start_btn = ctk.CTkButton(row2, text="▶ START", width=110, height=36, fg_color="#27ae60",
                                       hover_color="#2ecc71", font=ctk.CTkFont(weight="bold"), command=self.start_clicker)
        self.start_btn.pack(side="left", padx=3)
        self.pause_btn = ctk.CTkButton(row2, text="⏸ PAUSE", width=110, height=36, fg_color="#f39c12",
                                       hover_color="#f1c40f", font=ctk.CTkFont(weight="bold"),
                                       command=self.toggle_pause, state="disabled")
        self.pause_btn.pack(side="left", padx=3)
        self.stop_btn = ctk.CTkButton(row2, text="■ STOP", width=110, height=36, fg_color="#c0392b",
                                      hover_color="#e74c3c", font=ctk.CTkFont(weight="bold"),
                                      command=self.stop_clicker, state="disabled")
        self.stop_btn.pack(side="left", padx=3)
        ctk.CTkButton(row2, text="📍 Capture (`)", width=120, height=36, command=self.capture_position).pack(side="left", padx=10)

        row3 = ctk.CTkFrame(ctrl, fg_color="transparent")
        row3.pack(fill="x", padx=8, pady=(4, 8))
        ctk.CTkButton(row3, text="💾 Export", width=90, command=self.export_profile).pack(side="left", padx=3)
        ctk.CTkButton(row3, text="📂 Import", width=90, command=self.import_profile).pack(side="left", padx=3)
        ctk.CTkButton(row3, text="🌐 Web Sites", width=100, command=self.open_websites).pack(side="left", padx=3)
        ctk.CTkButton(row3, text="✏️ Edit Sites", width=100, command=self.edit_websites).pack(side="left", padx=3)
        ctk.CTkButton(row3, text="🔑 Credentials", width=110, fg_color="#8e44ad", hover_color="#9b59b6",
                      command=self.manage_credentials).pack(side="left", padx=8)

        # Status
        status_f = ctk.CTkFrame(self, height=52)
        status_f.pack(fill="x", padx=15, pady=(4, 12))
        status_f.pack_propagate(False)
        self.status_label = ctk.CTkLabel(
            status_f,
            text="Ready  |  Alt+1-5 = User   Shift+Alt+1-5 = Pass   Ctrl+Shift+Alt+1-5 = Login   ` = Capture   F9 = Start/Stop",
            font=ctk.CTkFont(size=12), anchor="w"
        )
        self.status_label.pack(fill="both", padx=12, pady=8)

    # ---------------- Profile System ----------------
    def _get_profile_path(self, name: str) -> Path:
        safe = "".join(c for c in name if c.isalnum() or c in " -_").strip()
        return PROFILES_DIR / f"{safe}.json"

    def _load_profile_list(self):
        profiles = ["Default"]
        for f in PROFILES_DIR.glob("*.json"):
            if f.stem != "Default":
                profiles.append(f.stem)
        self.profile_menu.configure(values=sorted(set(profiles)))
        self.profile_var.set(self.current_profile)

    def _load_profile(self, name: str):
        path = self._get_profile_path(name)
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.locations = data.get("locations", [])
                self.websites = data.get("websites", DEFAULT_WEBSITES.copy())
                self.credentials = data.get("credentials", self._empty_credentials())
                while len(self.credentials) < 5:
                    self.credentials.append({"label": f"Slot {len(self.credentials)+1}", "username": "", "password": ""})
                self.credentials = self.credentials[:5]
                self.interval_var.set(str(data.get("interval", "5")))
                self.delay_var.set(str(data.get("delay", "1.0")))
            except Exception as e:
                messagebox.showerror("Load Error", str(e))
                self._reset_to_empty()
        else:
            self._reset_to_empty()
        self.current_profile = name
        self.profile_var.set(name)
        self.refresh_listbox()
        self.status_label.configure(text=f"Loaded profile: {name}")

    def _reset_to_empty(self):
        self.locations = []
        self.websites = DEFAULT_WEBSITES.copy()
        self.credentials = self._empty_credentials()
        self.interval_var.set("5")
        self.delay_var.set("1.0")

    def _save_profile_data(self, name: str):
        data = {
            "locations": self.locations,
            "websites": self.websites,
            "credentials": self.credentials,
            "interval": self.interval_var.get(),
            "delay": self.delay_var.get(),
            "saved_at": datetime.now().isoformat()
        }
        with open(self._get_profile_path(name), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def on_profile_change(self, choice):
        if choice == self.current_profile:
            return
        self._save_profile_data(self.current_profile)
        self._load_profile(choice)

    def new_profile(self):
        name = simpledialog.askstring("New Profile", "Profile name:", parent=self)
        if not name or not name.strip():
            return
        name = name.strip()
        if self._get_profile_path(name).exists():
            messagebox.showwarning("Exists", f"'{name}' already exists.")
            return
        self._save_profile_data(self.current_profile)
        self._reset_to_empty()
        self.current_profile = name
        self._save_profile_data(name)
        self._load_profile_list()
        self.profile_var.set(name)
        self.refresh_listbox()
        self.status_label.configure(text=f"Created: {name}")

    def save_current_profile(self):
        self._save_profile_data(self.current_profile)
        self.status_label.configure(text=f"Saved: {self.current_profile}")

    def rename_profile(self):
        if self.current_profile == "Default":
            messagebox.showinfo("Info", "Default cannot be renamed.")
            return
        new = simpledialog.askstring("Rename", "New name:", initialvalue=self.current_profile, parent=self)
        if not new or new.strip() == self.current_profile:
            return
        new = new.strip()
        old_p, new_p = self._get_profile_path(self.current_profile), self._get_profile_path(new)
        if new_p.exists():
            messagebox.showwarning("Exists", f"'{new}' already exists.")
            return
        old_p.rename(new_p)
        self.current_profile = new
        self._load_profile_list()
        self.profile_var.set(new)
        self.status_label.configure(text=f"Renamed to: {new}")

    def delete_profile(self):
        if self.current_profile == "Default":
            messagebox.showinfo("Info", "Default cannot be deleted.")
            return
        if not messagebox.askyesno("Delete", f"Delete '{self.current_profile}'?"):
            return
        p = self._get_profile_path(self.current_profile)
        if p.exists():
            p.unlink()
        self._load_profile("Default")
        self._load_profile_list()
        self.status_label.configure(text="Deleted → switched to Default")

    def export_profile(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")],
                                            initialfile=f"{self.current_profile}.json")
        if path:
            self._save_profile_data(self.current_profile)
            shutil.copy2(self._get_profile_path(self.current_profile), path)
            self.status_label.configure(text=f"Exported: {os.path.basename(path)}")

    def import_profile(self):
        path = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if not path:
            return
        name = simpledialog.askstring("Import", "Name for imported profile:", parent=self)
        if not name:
            return
        name = name.strip()
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            with open(self._get_profile_path(name), "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            self._load_profile_list()
            self._load_profile(name)
            self.status_label.configure(text=f"Imported as: {name}")
        except Exception as e:
            messagebox.showerror("Import Error", str(e))

    # ---------------- Credentials ----------------
    def manage_credentials(self):
        dialog = CredentialsDialog(self, self.credentials)
        self.wait_window(dialog)
        if dialog.result is not None:
            self.credentials = dialog.result
            self.status_label.configure(text="Credentials updated")

    def _type_text(self, text: str):
        """Hotkey typing – short delay so target field can keep focus, then types."""
        if not text:
            self.after(0, lambda: self.status_label.configure(text="No text saved in this slot"))
            return

        def do_type():
            try:
                time.sleep(0.4)
                pyautogui.write(text, interval=0.02)
                self.after(0, lambda: self.status_label.configure(text="✓ Typed"))
            except Exception as e:
                self.after(0, lambda: self.status_label.configure(text=f"Type error: {e}"))

        threading.Thread(target=do_type, daemon=True).start()

    def _type_login(self, username: str, password: str):
        def do_login():
            try:
                time.sleep(0.4)
                if username:
                    pyautogui.write(username, interval=0.02)
                    time.sleep(0.1)
                    pyautogui.press("tab")
                    time.sleep(0.1)
                if password:
                    pyautogui.write(password, interval=0.02)
                self.after(0, lambda: self.status_label.configure(text="✓ Login typed"))
            except Exception as e:
                self.after(0, lambda: self.status_label.configure(text=f"Login error: {e}"))

        threading.Thread(target=do_login, daemon=True).start()

    # ---------------- Locations ----------------
    def refresh_listbox(self):
        self.location_listbox.delete(0, tk.END)
        for i, loc in enumerate(self.locations):
            ct = loc.get("click_type", "Left")
            self.location_listbox.insert(tk.END, f"{i+1:2}. {loc['name']:<22} ({loc['x']:>5},{loc['y']:>5}) [{ct}]")

    def add_location_dialog(self):
        d = LocationDialog(self, "Add Location")
        self.wait_window(d)
        if d.result:
            self.locations.append(d.result)
            self.refresh_listbox()

    def edit_location(self):
        sel = self.location_listbox.curselection()
        if not sel:
            messagebox.showwarning("Select", "Select a location first.")
            return
        idx = sel[0]
        d = LocationDialog(self, "Edit Location", self.locations[idx])
        self.wait_window(d)
        if d.result:
            self.locations[idx] = d.result
            self.refresh_listbox()

    def remove_location(self):
        sel = self.location_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        if messagebox.askyesno("Remove", f"Remove '{self.locations[idx]['name']}'?"):
            del self.locations[idx]
            self.refresh_listbox()

    def clear_locations(self):
        if self.locations and messagebox.askyesno("Clear", "Clear all locations?"):
            self.locations.clear()
            self.refresh_listbox()

    def capture_position(self):
        x, y = pyautogui.position()
        self.locations.append({"name": f"Point {len(self.locations)+1}", "x": x, "y": y, "click_type": "Left"})
        self.refresh_listbox()
        self.status_label.configure(text=f"Captured ({x}, {y})")

    # ---------------- Clicker Engine ----------------
    def start_clicker(self):
        if not self.locations:
            messagebox.showwarning("Empty", "Add at least one location.")
            return
        if self.is_running:
            return
        self.is_running = True
        self.is_paused = False
        self.stop_event.clear()
        self.pause_event.set()
        self.start_btn.configure(state="disabled")
        self.pause_btn.configure(state="normal", text="⏸ PAUSE")
        self.stop_btn.configure(state="normal")
        self.clicker_thread = threading.Thread(target=self._clicker_loop, daemon=True)
        self.clicker_thread.start()

    def toggle_pause(self):
        if not self.is_running:
            return
        if self.is_paused:
            self.is_paused = False
            self.pause_event.set()
            self.pause_btn.configure(text="⏸ PAUSE")
            self.status_label.configure(text="Resumed")
        else:
            self.is_paused = True
            self.pause_event.clear()
            self.pause_btn.configure(text="▶ RESUME")
            self.status_label.configure(text="Paused")

    def stop_clicker(self):
        self.is_running = False
        self.is_paused = False
        self.stop_event.set()
        self.pause_event.set()
        self.start_btn.configure(state="normal")
        self.pause_btn.configure(state="disabled", text="⏸ PAUSE")
        self.stop_btn.configure(state="disabled")
        self.status_label.configure(text="Stopped")

    def _clicker_loop(self):
        try:
            delay = float(self.delay_var.get())
        except ValueError:
            delay = 1.0
        try:
            interval_sec = float(self.interval_var.get()) * 60
        except ValueError:
            interval_sec = 300

        while not self.stop_event.is_set():
            self.pause_event.wait()
            if self.stop_event.is_set():
                break
            for i, loc in enumerate(self.locations):
                if self.stop_event.is_set():
                    break
                self.pause_event.wait()
                if self.stop_event.is_set():
                    break
                self.status_label.configure(text=f"Clicking {i+1}/{len(self.locations)} → {loc['name']}")
                try:
                    pyautogui.moveTo(loc["x"], loc["y"], duration=0.12)
                    ct = loc.get("click_type", "Left")
                    if ct == "Left":
                        pyautogui.click()
                    elif ct == "Right":
                        pyautogui.rightClick()
                    elif ct == "Double":
                        pyautogui.doubleClick()
                    elif ct == "Middle":
                        pyautogui.middleClick()
                except Exception as e:
                    self.status_label.configure(text=f"Click error: {e}")
                end = time.time() + delay
                while time.time() < end and not self.stop_event.is_set():
                    self.pause_event.wait(timeout=0.05)
            if self.stop_event.is_set():
                break
            remaining = interval_sec
            while remaining > 0 and not self.stop_event.is_set():
                self.pause_event.wait()
                if self.stop_event.is_set():
                    break
                m, s = divmod(int(remaining), 60)
                self.status_label.configure(text=f"Next loop in {m:02d}:{s:02d}  |  {self.current_profile}")
                time.sleep(1)
                remaining -= 1
        self.is_running = False
        self.after(0, lambda: self.start_btn.configure(state="normal"))
        self.after(0, lambda: self.pause_btn.configure(state="disabled", text="⏸ PAUSE"))
        self.after(0, lambda: self.stop_btn.configure(state="disabled"))

    # ---------------- Hotkeys ----------------
    def _start_hotkey_listener(self):
        def is_ctrl():
            return any(k in self.pressed_keys for k in (Key.ctrl, Key.ctrl_l, Key.ctrl_r))

        def is_alt():
            return any(k in self.pressed_keys for k in (Key.alt, Key.alt_l, Key.alt_r, Key.alt_gr))

        def is_shift():
            return any(k in self.pressed_keys for k in (Key.shift, Key.shift_l, Key.shift_r))

        def on_press(key):
            self.pressed_keys.add(key)

            # ----- ` = Capture position -----
            try:
                if getattr(key, "char", None) == HOTKEY_CAPTURE:
                    self.after(0, self.capture_position)
                    return
            except Exception:
                pass

            # ----- F9 = Start / Pause -----
            if key == Key.f9:
                self.after(0, self._hotkey_toggle)
                return

            # ----- Emergency stop -----
            if key == Key.esc or ({Key.ctrl, Key.shift, KeyCode.from_char("q")}.issubset(self.pressed_keys)):
                self.after(0, self.emergency_stop)
                return

            # ===== Alt + 1-5 / Shift+Alt + 1-5 =====
            # Use virtual key codes so modifiers don't cancel detection
            # VK_1=0x31 ... VK_5=0x35
            vk = getattr(key, "vk", None)
            digit_map = {0x31: 0, 0x32: 1, 0x33: 2, 0x34: 3, 0x35: 4}

            if vk in digit_map:
                idx = digit_map[vk]
                ctrl = is_ctrl()
                shift = is_shift()
                alt = is_alt()
                cred = self.credentials[idx]

                if ctrl and shift and alt:
                    # Ctrl + Shift + Alt + 1-5 → Full Login
                    self.after(0, lambda: self.status_label.configure(text=f"Login → Slot {idx+1}"))
                    self._type_login(cred.get("username", ""), cred.get("password", ""))
                elif shift and alt and not ctrl:
                    # Shift + Alt + 1-5 → Password
                    self.after(0, lambda: self.status_label.configure(text=f"Password → Slot {idx+1}"))
                    self._type_text(cred.get("password", ""))
                elif alt and not shift and not ctrl:
                    # Alt + 1-5 → Username
                    self.after(0, lambda: self.status_label.configure(text=f"Username → Slot {idx+1}"))
                    self._type_text(cred.get("username", ""))
                return

        def on_release(key):
            self.pressed_keys.discard(key)

        self.listener = Listener(on_press=on_press, on_release=on_release)
        self.listener.daemon = True
        self.listener.start()
        print("Hotkey listener started")

    def _hotkey_toggle(self):
        if not self.is_running:
            self.start_clicker()
        else:
            self.toggle_pause()

    def emergency_stop(self):
        self.stop_clicker()
        self.status_label.configure(text="⛔ EMERGENCY STOP")
        try:
            import winsound
            winsound.Beep(900, 180)
        except Exception:
            pass

    def open_websites(self):
        n = sum(1 for u in self.websites if u.strip())
        for u in self.websites:
            if u.strip():
                webbrowser.open_new(u)
        self.status_label.configure(text=f"Opened {n} site(s)")

    def edit_websites(self):
        d = WebsitesDialog(self, self.websites)
        self.wait_window(d)
        if d.result is not None:
            self.websites = d.result
            self.status_label.configure(text="Websites updated")

    def toggle_always_on_top(self):
        self.attributes("-topmost", self.always_on_top_var.get())

    def _update_status_loop(self):
        self.after(400, self._update_status_loop)

    def on_closing(self):
        try:
            self._save_profile_data(self.current_profile)
        except Exception:
            pass
        self.stop_clicker()
        if self.listener:
            self.listener.stop()
        self.destroy()


class LocationDialog(ctk.CTkToplevel):
    def __init__(self, parent, title="Location", initial=None):
        super().__init__(parent)
        self.title(title)
        self.geometry("370x300")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.result = None
        initial = initial or {"name": "", "x": 0, "y": 0, "click_type": "Left"}
        ctk.CTkLabel(self, text="Name:").pack(anchor="w", padx=18, pady=(16, 0))
        self.name_e = ctk.CTkEntry(self, width=320)
        self.name_e.pack(padx=18, pady=4)
        self.name_e.insert(0, initial.get("name", ""))
        fr = ctk.CTkFrame(self, fg_color="transparent")
        fr.pack(fill="x", padx=18, pady=8)
        ctk.CTkLabel(fr, text="X:").grid(row=0, column=0)
        self.x_e = ctk.CTkEntry(fr, width=90)
        self.x_e.grid(row=0, column=1, padx=4)
        self.x_e.insert(0, str(initial.get("x", 0)))
        ctk.CTkLabel(fr, text="Y:").grid(row=0, column=2, padx=(12, 0))
        self.y_e = ctk.CTkEntry(fr, width=90)
        self.y_e.grid(row=0, column=3, padx=4)
        self.y_e.insert(0, str(initial.get("y", 0)))
        ctk.CTkButton(fr, text="Use Current Mouse", width=140, command=self.use_current).grid(row=1, column=0, columnspan=4, pady=8)
        ctk.CTkLabel(self, text="Click Type:").pack(anchor="w", padx=18, pady=(6, 0))
        self.click_var = ctk.StringVar(value=initial.get("click_type", "Left"))
        ctk.CTkOptionMenu(self, values=["Left", "Right", "Double", "Middle"], variable=self.click_var, width=180).pack(padx=18, pady=4)
        bf = ctk.CTkFrame(self, fg_color="transparent")
        bf.pack(pady=14)
        ctk.CTkButton(bf, text="Save", width=90, command=self.save).pack(side="left", padx=8)
        ctk.CTkButton(bf, text="Cancel", width=90, fg_color="#7f8c8d", command=self.destroy).pack(side="left", padx=8)
        self.name_e.focus()

    def use_current(self):
        x, y = pyautogui.position()
        self.x_e.delete(0, tk.END)
        self.x_e.insert(0, str(x))
        self.y_e.delete(0, tk.END)
        self.y_e.insert(0, str(y))

    def save(self):
        try:
            self.result = {"name": self.name_e.get().strip() or "Unnamed", "x": int(self.x_e.get()),
                           "y": int(self.y_e.get()), "click_type": self.click_var.get()}
            self.destroy()
        except ValueError:
            messagebox.showerror("Error", "X and Y must be integers.")


class WebsitesDialog(ctk.CTkToplevel):
    def __init__(self, parent, websites):
        super().__init__(parent)
        self.title("Edit Websites")
        self.geometry("480x400")
        self.transient(parent)
        self.grab_set()
        self.result = None
        ctk.CTkLabel(self, text="One URL per line:", font=ctk.CTkFont(size=13)).pack(anchor="w", padx=14, pady=(12, 4))
        self.text = ctk.CTkTextbox(self, width=440, height=270)
        self.text.pack(padx=14, pady=4)
        self.text.insert("1.0", "\n".join(websites))
        bf = ctk.CTkFrame(self, fg_color="transparent")
        bf.pack(pady=12)
        ctk.CTkButton(bf, text="Save", width=100, command=self.save).pack(side="left", padx=8)
        ctk.CTkButton(bf, text="Cancel", width=100, fg_color="#7f8c8d", command=self.destroy).pack(side="left", padx=8)

    def save(self):
        lines = [l.strip() for l in self.text.get("1.0", "end").splitlines() if l.strip()]
        self.result = lines if lines else [""]
        self.destroy()


class CredentialsDialog(ctk.CTkToplevel):
    def __init__(self, parent, credentials):
        super().__init__(parent)
        self.title("Manage Credentials (per profile)")
        self.geometry("620x520")
        self.transient(parent)
        self.grab_set()
        self.result = None
        ctk.CTkLabel(self, text="5 credential slots • Saved inside the current profile",
                     font=ctk.CTkFont(size=13)).pack(pady=(12, 6), padx=12, anchor="w")
        self.entries = []
        container = ctk.CTkScrollableFrame(self, width=580, height=380)
        container.pack(padx=12, pady=6, fill="both", expand=True)
        for i in range(5):
            cred = credentials[i] if i < len(credentials) else {"label": f"Slot {i+1}", "username": "", "password": ""}
            frame = ctk.CTkFrame(container)
            frame.pack(fill="x", pady=6, padx=4)
            ctk.CTkLabel(frame, text=f"{i+1}", font=ctk.CTkFont(size=14, weight="bold"), width=30).grid(row=0, column=0, rowspan=3, padx=8)
            ctk.CTkLabel(frame, text="Label:").grid(row=0, column=1, sticky="w", padx=4)
            label_e = ctk.CTkEntry(frame, width=200)
            label_e.grid(row=0, column=2, padx=4, pady=2)
            label_e.insert(0, cred.get("label", f"Slot {i+1}"))
            ctk.CTkLabel(frame, text="Username:").grid(row=1, column=1, sticky="w", padx=4)
            user_e = ctk.CTkEntry(frame, width=280)
            user_e.grid(row=1, column=2, padx=4, pady=2)
            user_e.insert(0, cred.get("username", ""))
            ctk.CTkLabel(frame, text="Password:").grid(row=2, column=1, sticky="w", padx=4)
            pass_e = ctk.CTkEntry(frame, width=280, show="•")
            pass_e.grid(row=2, column=2, padx=4, pady=2)
            pass_e.insert(0, cred.get("password", ""))
            self.entries.append((label_e, user_e, pass_e))
        bf = ctk.CTkFrame(self, fg_color="transparent")
        bf.pack(pady=10)
        ctk.CTkButton(bf, text="Save Credentials", width=140, command=self.save).pack(side="left", padx=8)
        ctk.CTkButton(bf, text="Cancel", width=100, fg_color="#7f8c8d", command=self.destroy).pack(side="left", padx=8)
        ctk.CTkLabel(self,
                     text="Alt+1-5 = Username   |   Shift+Alt+1-5 = Password   |   Ctrl+Shift+Alt+1-5 = Full Login",
                     font=ctk.CTkFont(size=11), text_color="#aaaaaa").pack(pady=(0, 8))

    def save(self):
        self.result = []
        for label_e, user_e, pass_e in self.entries:
            self.result.append({
                "label": label_e.get().strip() or "Slot",
                "username": user_e.get(),
                "password": pass_e.get()
            })
        self.destroy()


if __name__ == "__main__":
    app = AutoClickerApp()
    app.mainloop()