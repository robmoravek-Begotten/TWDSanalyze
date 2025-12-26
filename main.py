import os
import json
import csv
import customtkinter as ctk
from tkinter import messagebox, filedialog
from datetime import datetime
import numpy as np
import matplotlib.pyplot as plt

GRID_SIZE = 4
ROUNDS_PER_DAY = 15
DAYS = 6
LANG_FILE = "lang.json"
CONFIG_FILE = "config.json"
DATA_FILE = "twds_data.json"
BACKUP_DIR = "backups"
MAX_BACKUPS = 10

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

def minimize_console():
    try:
        import ctypes
        ctypes.windll.user32.ShowWindow(ctypes.windll.kernel32.GetConsoleWindow(), 6)
    except Exception:
        pass

def center_window(window, width=700, height=720):
    window.update_idletasks()
    screen_width = window.winfo_screenwidth()
    screen_height = window.winfo_screenheight()
    x = (screen_width // 2) - (width // 2)
    y = (screen_height // 2) - (height // 2)
    window.geometry(f"{width}x{height}+{x}+{y}")

def load_lang():
    with open(LANG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def get_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)

def get_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def auto_backup(data):
    if not os.path.exists(BACKUP_DIR):
        os.makedirs(BACKUP_DIR)
    now = datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = os.path.join(BACKUP_DIR, f"twds_data_{now}.json")
    with open(fname, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    backups = sorted([os.path.join(BACKUP_DIR, f) for f in os.listdir(BACKUP_DIR) if f.endswith(".json")])
    if len(backups) > MAX_BACKUPS:
        for f in backups[:-MAX_BACKUPS]:
            os.remove(f)

class PlayerManagerDialog(ctk.CTkToplevel):
    def __init__(self, master, players, callback):
        super().__init__(master)
        self.title("Správa hráčů")
        self.geometry("370x290")
        self.resizable(False, False)
        self.players = players.copy()
        self.callback = callback
        self.selected = ctk.StringVar(value=players[0] if players else "")

        ctk.CTkLabel(self, text="Vyber hráče:").pack(pady=(12, 4))
        self.listbox = ctk.CTkOptionMenu(self, values=players, variable=self.selected)
        self.listbox.pack(pady=2)

        ctk.CTkLabel(self, text="Přidat hráče:").pack(pady=(16, 2))
        self.add_entry = ctk.CTkEntry(self)
        self.add_entry.pack()
        ctk.CTkButton(self, text="Přidat", command=self.add_player).pack(pady=2)

        ctk.CTkButton(self, text="Odebrat vybraného", command=self.remove_player).pack(pady=4)

        ctk.CTkLabel(self, text="Přejmenovat vybraného:").pack(pady=(12, 2))
        rename_frame = ctk.CTkFrame(self)
        rename_frame.pack(pady=(2, 2))
        self.rename_entry = ctk.CTkEntry(rename_frame)
        self.rename_entry.pack(side="left", padx=(0, 6))
        ctk.CTkButton(rename_frame, text="Přejmenovat", command=self.rename_player, width=100).pack(side="left")

    def add_player(self):
        new = self.add_entry.get().strip()
        if new and new not in self.players:
            self.callback("add", new, self.selected.get())
            self.destroy()
    def remove_player(self):
        self.callback("remove", self.selected.get(), None)
        self.destroy()
    def rename_player(self):
        newname = self.rename_entry.get().strip()
        if newname and newname not in self.players:
            self.callback("rename", self.selected.get(), newname)
            self.destroy()

class HeatmapDialog(ctk.CTkToplevel):
    def __init__(self, master, players, callback):
        super().__init__(master)
        self.title("Heatmapa – volba typu")
        self.geometry("400x310")
        self.callback = callback

        self.scope = ctk.StringVar(value="all")
        rb1 = ctk.CTkRadioButton(self, text="Všichni hráči", variable=self.scope, value="all", command=self._change_scope)
        rb2 = ctk.CTkRadioButton(self, text="Jeden hráč", variable=self.scope, value="one", command=self._change_scope)
        rb1.pack(pady=(14,2))
        rb2.pack()

        self.player_label = ctk.CTkLabel(self, text="Vyber hráče:")
        self.player_selector = ctk.CTkOptionMenu(self, values=players)
        self.player_selector.set(players[0])
        ctk.CTkLabel(self, text="Typ heatmapy:").pack(pady=(12, 4))
        self.type = ctk.StringVar(value="Celkově")
        self.type_menu = ctk.CTkOptionMenu(
            self,
            values=["Celkově", "Jeden týden", "Jeden den napříč časem", "Konkrétní den v týdnu"],
            variable=self.type,
            command=lambda _: self._change_scope()
        )
        self.type_menu.pack(pady=2)

        self.day_label = ctk.CTkLabel(self, text="Den (1–6):")
        self.day_entry = ctk.CTkEntry(self, width=40)
        self.week_label = ctk.CTkLabel(self, text="Týden (číslo):")
        self.week_entry = ctk.CTkEntry(self, width=40)

        ctk.CTkButton(self, text="Vykreslit", command=self._on_ok).pack(pady=13)
        self._change_scope()

    def _change_scope(self):
        for w in [self.player_label, self.player_selector, self.week_label, self.week_entry, self.day_label, self.day_entry]:
            try: w.pack_forget()
            except: pass

        typ = self.type.get()
        scope = self.scope.get()
        if scope == "all":
            self.type_menu.configure(values=["Celkově", "Jeden den napříč časem"])
            if typ == "Jeden den napříč časem":
                self.day_label.pack()
                self.day_entry.pack()
        else:
            self.type_menu.configure(values=["Celkově", "Jeden týden", "Jeden den napříč časem", "Konkrétní den v týdnu"])
            self.player_label.pack(pady=(2, 2))
            self.player_selector.pack(pady=(0, 6))
            if typ == "Jeden týden":
                self.week_label.pack()
                self.week_entry.pack()
            elif typ == "Jeden den napříč časem":
                self.day_label.pack()
                self.day_entry.pack()
            elif typ == "Konkrétní den v týdnu":
                self.day_label.pack()
                self.day_entry.pack()
                self.week_label.pack()
                self.week_entry.pack()
        self.type_menu.pack(pady=2)

    def _on_ok(self):
        scope = self.scope.get()
        typ = self.type.get()
        result = {"scope": scope, "type": typ}
        if scope == "one":
            result["player"] = self.player_selector.get()
        if typ in ["Jeden den napříč časem", "Konkrétní den v týdnu"]:
            day = self.day_entry.get().strip()
            try:
                result["day"] = int(day)
                if not (1 <= result["day"] <= DAYS):
                    raise ValueError
            except:
                messagebox.showerror("Chyba", f"Den musí být číslo 1–{DAYS}")
                return
        if typ in ["Jeden týden", "Konkrétní den v týdnu"]:
            week = self.week_entry.get().strip()
            try:
                result["week"] = int(week)
            except:
                messagebox.showerror("Chyba", "Týden musí být číslo.")
                return
        self.destroy()
        self.callback(result)

class TWDSApp(ctk.CTk):
    def __init__(self):
        minimize_console()
        super().__init__()
        self.langs = load_lang()
        self.config = get_config()
        self.language = self.config.get("lang", "cs")
        self.L = self.langs.get(self.language, self.langs["cs"])
        if "players" in self.config and isinstance(self.config["players"], list) and self.config["players"]:
            self.players = self.config["players"]
        else:
            self.players = ["Výchozí"]
            self.config["players"] = self.players
            save_config(self.config)
        self.selected_player = self.players[0]
        self.current_day = 1
        self.current_round = 1

        self.data = get_data()
        # MIGRACE ZE STARÉHO FORMÁTU NA NOVÝ
        if isinstance(self.data, dict):
            migrated = []
            for player, pdata in self.data.items():
                for day, daydata in pdata.items():
                    for rnd, recs in daydata.items():
                        for rec in recs:
                            migrated.append({
                                "player": player,
                                "day": int(day),
                                "round": int(rnd),
                                "week": rec.get("week", 1) if isinstance(rec, dict) else 1,
                                "pos": rec["pos"] if isinstance(rec, dict) and "pos" in rec else rec if isinstance(rec, int) else None,
                                "time": rec.get("time", "") if isinstance(rec, dict) else ""
                            })
            self.data = migrated
            save_data(self.data)

        self.title(self.L["app_title"])
        self.geometry("700x720")
        self.resizable(False, False)
        center_window(self, 700, 720)
        self.create_widgets()
        self.refresh_last_label()

    def create_widgets(self):
        top_frame = ctk.CTkFrame(self)
        top_frame.pack(pady=(10, 5))
        self.player_manage_btn = ctk.CTkButton(top_frame, text="⚙️", width=35, command=self.open_player_manager)
        self.player_manage_btn.pack(side="left", padx=4)
        self.player_selector = ctk.CTkOptionMenu(top_frame, values=self.players, command=self.change_player, width=180)
        self.player_selector.set(self.selected_player)
        self.player_selector.pack(side="left", padx=8)
        self.lang_selector = ctk.CTkOptionMenu(top_frame, values=list(self.langs.keys()), command=self.change_lang, width=70)
        self.lang_selector.set(self.language)
        self.lang_selector.pack(side="left", padx=8)
        self.help_btn = ctk.CTkButton(top_frame, text=self.L["help"], command=self.show_help, width=90)
        self.help_btn.pack(side="left", padx=8)

        middle_frame = ctk.CTkFrame(self)
        middle_frame.pack(pady=(0, 9))
        self.day_frame = ctk.CTkFrame(middle_frame)
        self.day_frame.pack(side="left", padx=(0, 10))
        self.day_label = ctk.CTkLabel(self.day_frame, text=self.L["day"], font=("Arial", 15, "bold"))
        self.day_label.pack(pady=3)
        self.day_buttons = []
        for i in range(1, DAYS + 1):
            btn = ctk.CTkButton(self.day_frame, text=str(i), width=36, height=28, font=("Arial", 13, "bold"),
                                command=lambda v=i: self.change_day(v))
            btn.pack(pady=1)
            self.day_buttons.append(btn)
        self.grid_frame = ctk.CTkFrame(middle_frame)
        self.grid_frame.pack(side="left")
        self.grid_buttons = []
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                idx = r * GRID_SIZE + c
                btn = ctk.CTkButton(
                    self.grid_frame, text=str(idx+1), width=56, height=56,
                    font=("Arial", 17, "bold"),
                    command=lambda i=idx+1: self.record_selection(i))
                btn.grid(row=r, column=c, padx=3, pady=3)
                self.grid_buttons.append(btn)
        self.round_frame = ctk.CTkFrame(middle_frame)
        self.round_frame.pack(side="left", padx=(10, 0))
        self.round_label = ctk.CTkLabel(self.round_frame, text=self.L["round"], font=("Arial", 15, "bold"))
        self.round_label.pack(pady=3)
        self.round_buttons = []
        for i in range(1, ROUNDS_PER_DAY + 1):
            btn = ctk.CTkButton(self.round_frame, text=str(i), width=36, height=18, font=("Arial", 11, "bold"),
                                command=lambda v=i: self.change_round(v))
            btn.pack(pady=0)
            self.round_buttons.append(btn)

        self.last_label = ctk.CTkLabel(self, text="", font=("Arial", 13, "italic"))
        self.last_label.pack(pady=(3, 2))

        bottom_frame = ctk.CTkFrame(self)
        bottom_frame.pack(pady=5)
        self.stats_btn = ctk.CTkButton(bottom_frame, text=self.L["stats"], command=self.show_stats, width=97)
        self.stats_btn.pack(side="left", padx=4, pady=4)
        self.heatmap_btn = ctk.CTkButton(bottom_frame, text=self.L["heatmap"], command=self.show_heatmap_popup, width=97)
        self.heatmap_btn.pack(side="left", padx=4, pady=4)
        self.export_btn = ctk.CTkButton(bottom_frame, text=self.L["export"], command=self.export_json, width=97)
        self.export_btn.pack(side="left", padx=4, pady=4)
        self.import_btn = ctk.CTkButton(bottom_frame, text=self.L["import"], command=self.import_json, width=97)
        self.import_btn.pack(side="left", padx=4, pady=4)
        self.csv_btn = ctk.CTkButton(bottom_frame, text="CSV", command=self.export_csv, width=70)
        self.csv_btn.pack(side="left", padx=4, pady=4)
        self.backup_btn = ctk.CTkButton(bottom_frame, text=self.L["backup"], command=self.trigger_auto_backup, width=97)
        self.backup_btn.pack(side="left", padx=4, pady=4)

    def open_player_manager(self):
        PlayerManagerDialog(self, self.players, self.player_manager_callback)

    def player_manager_callback(self, action, name, new=None):
        if action == "add":
            if name not in self.players:
                self.players.append(name)
                self.selected_player = name
                self.player_selector.configure(values=self.players)
                self.player_selector.set(name)
                self.config["players"] = self.players
                save_config(self.config)
                save_data(self.data)
                self.refresh_last_label()
        elif action == "remove":
            if name in self.players and len(self.players) > 1:
                self.players.remove(name)
                self.selected_player = self.players[0]
                self.player_selector.configure(values=self.players)
                self.player_selector.set(self.selected_player)
                self.config["players"] = self.players
                save_config(self.config)
                save_data(self.data)
                self.refresh_last_label()
        elif action == "rename":
            if name in self.players and new not in self.players:
                idx = self.players.index(name)
                self.players[idx] = new
                if self.selected_player == name:
                    self.selected_player = new
                self.player_selector.configure(values=self.players)
                self.player_selector.set(self.selected_player)
                self.config["players"] = self.players
                save_config(self.config)
                save_data(self.data)
                self.refresh_last_label()

    def record_selection(self, index):
        existing = [z for z in self.data if z["player"] == self.selected_player]
        week = 1
        if existing:
            max_week = max(z["week"] for z in existing)
            last = [z for z in existing if z["week"] == max_week]
            if last and last[-1]["day"] == DAYS and last[-1]["round"] == ROUNDS_PER_DAY:
                week = max_week + 1
            else:
                week = max_week
        now = datetime.now().isoformat()
        z = {
            "player": self.selected_player,
            "day": self.current_day,
            "round": self.current_round,
            "week": week,
            "pos": index,
            "time": now
        }
        self.data.append(z)
        save_data(self.data)
        auto_backup(self.data)
        if self.current_round < ROUNDS_PER_DAY:
            self.current_round += 1
        self.refresh_last_label()

    def refresh_last_label(self):
        filtered = [z for z in self.data if z["player"] == self.selected_player and z["day"] == self.current_day and z["round"] == self.current_round]
        if filtered:
            last = filtered[-1]
            self.last_label.configure(
                text=f"{self.L['player']} {self.selected_player} – {self.L['day']} {self.current_day}, {self.L['round']} {self.current_round}: {last['pos']} ({last['time'][:19]})")
        else:
            self.last_label.configure(
                text=f"{self.L['player']} {self.selected_player} – {self.L['day']} {self.current_day}, {self.L['round']} {self.current_round}: -")
        self.highlight_buttons()

    def highlight_buttons(self):
        for i, btn in enumerate(self.day_buttons):
            btn.configure(fg_color="#369" if i+1 == self.current_day else "#222")
        for i, btn in enumerate(self.round_buttons):
            btn.configure(fg_color="#964" if i+1 == self.current_round else "#222")

    def change_player(self, value):
        self.selected_player = value
        self.refresh_last_label()

    def change_day(self, value):
        self.current_day = int(value)
        self.refresh_last_label()

    def change_round(self, value):
        self.current_round = int(value)
        self.refresh_last_label()

    def show_help(self):
        messagebox.showinfo(self.L["help"], self.L["simple_help"])

    def show_stats(self):
        counts = [0] * (GRID_SIZE * GRID_SIZE)
        for z in self.data:
            counts[z["pos"]-1] += 1
        stat_text = ""
        for i, c in enumerate(counts):
            stat_text += f"{self.L['select_pos']} {i+1}: {c}x\n"
        messagebox.showinfo(self.L["stats"], stat_text)

    def show_heatmap_popup(self):
        HeatmapDialog(self, self.players, self._show_heatmap_logic)

    def _show_heatmap_logic(self, opts):
        counts = [0] * (GRID_SIZE * GRID_SIZE)
        z = []
        if opts["scope"] == "all":
            if opts["type"] == "Celkově":
                z = self.data
            elif opts["type"] == "Jeden den napříč časem":
                day = opts.get("day")
                z = [x for x in self.data if x["day"] == day]
        else:
            player = opts.get("player")
            typ = opts["type"]
            if typ == "Celkově":
                z = [x for x in self.data if x["player"] == player]
            elif typ == "Jeden týden":
                week = opts.get("week")
                z = [x for x in self.data if x["player"] == player and x["week"] == week]
            elif typ == "Jeden den napříč časem":
                day = opts.get("day")
                z = [x for x in self.data if x["player"] == player and x["day"] == day]
            elif typ == "Konkrétní den v týdnu":
                day = opts.get("day")
                week = opts.get("week")
                z = [x for x in self.data if x["player"] == player and x["day"] == day and x["week"] == week]
        for rec in z:
            counts[rec["pos"]-1] += 1
        grid = np.array(counts).reshape((GRID_SIZE, GRID_SIZE))
        plt.figure(figsize=(5, 5))
        im = plt.imshow(grid, cmap="YlOrRd", interpolation="nearest")
        plt.title("Heatmapa")
        vmin, vmax = np.min(grid), np.max(grid)
        for (i, j), val in np.ndenumerate(grid):
            if vmax == 0:
                color = [0, 0, 0]
            else:
                norm = (val - vmin) / (vmax - vmin) if vmax > vmin else 0
                color = im.cmap(norm)
            brightness = 0.299*color[0] + 0.587*color[1] + 0.114*color[2]
            fontcolor = "black" if brightness > 0.6 else "white"
            plt.text(j, i, str(val), ha='center', va='center', color=fontcolor, fontsize=18, fontweight='bold')
        plt.colorbar(im, label="Počet výběrů")
        plt.xticks(range(GRID_SIZE))
        plt.yticks(range(GRID_SIZE))
        plt.tight_layout()
        plt.show()

    def export_json(self):
        file_path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON soubory", "*.json")])
        if file_path:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            messagebox.showinfo(self.L["export"], f"Data byla exportována do\n{file_path}")

    def import_json(self):
        file_path = filedialog.askopenfilename(filetypes=[("JSON soubory", "*.json")])
        if file_path:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    imported = json.load(f)
                for rec in imported:
                    if rec not in self.data:
                        self.data.append(rec)
                save_data(self.data)
                messagebox.showinfo(self.L["import"], "Data byla úspěšně importována a sloučena.")
                self.refresh_last_label()
            except Exception as e:
                messagebox.showerror(self.L["import"], f"Chyba importu: {e}")

    def export_csv(self):
        file_path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV soubory", "*.csv")])
        if file_path:
            with open(file_path, "w", newline="", encoding="utf-8") as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(["player", "week", "day", "round", "position", "time"])
                for z in self.data:
                    writer.writerow([z["player"], z["week"], z["day"], z["round"], z["pos"], z["time"]])
            messagebox.showinfo("CSV", f"Data byla exportována do\n{file_path}")

    def trigger_auto_backup(self):
        auto_backup(self.data)
        messagebox.showinfo(self.L["backup"], "Automatická záloha byla vytvořena ve složce backups.")

    def change_lang(self, langcode):
        self.language = langcode
        self.L = self.langs[self.language]
        self.config["lang"] = langcode
        save_config(self.config)
        self.title(self.L["app_title"])
        self.day_label.configure(text=self.L["day"])
        self.round_label.configure(text=self.L["round"])
        self.help_btn.configure(text=self.L["help"])
        self.stats_btn.configure(text=self.L["stats"])
        self.heatmap_btn.configure(text=self.L["heatmap"])
        self.export_btn.configure(text=self.L["export"])
        self.import_btn.configure(text=self.L["import"])
        self.backup_btn.configure(text=self.L["backup"])
        self.refresh_last_label()

if __name__ == "__main__":
    app = TWDSApp()
    app.mainloop()
