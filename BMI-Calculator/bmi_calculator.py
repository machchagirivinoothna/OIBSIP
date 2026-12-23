
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import sqlite3
import hashlib
import secrets
import csv
import os
from datetime import datetime

import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# PDF report generation (install with: python -m pip install reportlab)
try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


# ==========================================
# CONFIGURATION
# ==========================================

DB_NAME = "bmi_users.db"

BG = "#0A1024"
CARD = "#101A35"
CARD2 = "#142343"
BLUE = "#2563EB"
ACCENT = "#60A5FA"
WHITE = "#FFFFFF"
MUTED = "#AAB9D6"
GREEN = "#22C55E"
RED = "#EF4444"

FONT = "Segoe UI"

THEMES = {
    "Dark": {
        "BG": "#0A1024", "CARD": "#101A35", "CARD2": "#142343",
        "BLUE": "#2563EB", "ACCENT": "#60A5FA", "WHITE": "#FFFFFF",
        "MUTED": "#AAB9D6", "GREEN": "#22C55E", "RED": "#EF4444"
    },
    "Light": {
        "BG": "#F1F5F9", "CARD": "#FFFFFF", "CARD2": "#E2E8F0",
        "BLUE": "#2563EB", "ACCENT": "#1D4ED8", "WHITE": "#172033",
        "MUTED": "#526078", "GREEN": "#15803D", "RED": "#B91C1C"
    }
}


# ==========================================
# DATABASE
# ==========================================

def connect_db():
    return sqlite3.connect(DB_NAME)


def setup_database():
    conn = connect_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            salt TEXT NOT NULL,
            recovery_hash TEXT,
            recovery_salt TEXT,
            created_at TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS bmi_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            weight REAL NOT NULL,
            height REAL NOT NULL,
            bmi REAL NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS user_settings (
            user_id INTEGER PRIMARY KEY,
            theme TEXT NOT NULL DEFAULT 'Dark',
            font_size TEXT NOT NULL DEFAULT 'Medium',
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    cur.execute("PRAGMA table_info(users)")
    columns = [row[1] for row in cur.fetchall()]

    if "recovery_hash" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN recovery_hash TEXT")

    if "recovery_salt" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN recovery_salt TEXT")

    if "created_at" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN created_at TEXT")

    cur.execute("""
        UPDATE users
        SET created_at = ?
        WHERE created_at IS NULL
    """, (datetime.now().strftime("%d %b %Y"),))

    conn.commit()
    conn.close()


def hash_password(password, salt=None):
    if salt is None:
        salt = secrets.token_hex(16)

    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        200000
    ).hex()

    return hashed, salt


# ==========================================
# MAIN APPLICATION
# ==========================================

class BMICalculator:

    def __init__(self, root):
        self.root = root
        self.root.title("BMI Calculator | Dashboard 2.0")
        self.root.geometry("1150x750")
        self.root.minsize(950, 650)
        self.root.configure(bg=BG)

        self.current_user = None
        self.current_user_id = None
        self.page = None
        self.canvas = None
        self.selected_theme = "Dark"
        self.selected_font_size = "Medium"
        self.ui_font_size = 11

        self.setup_styles()
        self.show_login()

    # ======================================
    # STYLES
    # ======================================

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "Treeview",
            background=CARD,
            foreground=WHITE,
            fieldbackground=CARD,
            rowheight=35,
            font=(FONT, 10)
        )

        style.configure(
            "Treeview.Heading",
            background=BLUE,
            foreground=WHITE,
            font=(FONT, 10, "bold")
        )

        style.map(
            "Treeview",
            background=[("selected", BLUE)],
            foreground=[("selected", WHITE)]
        )

        style.configure(
            "TCombobox",
            fieldbackground=BG,
            background=CARD2,
            foreground=WHITE
        )

    def button(self, parent, text, command, color=None):
        if color is None:
            color = BLUE

        btn = tk.Button(
            parent,
            text=text,
            command=command,
            bg=color,
            fg=WHITE,
            activebackground=ACCENT,
            activeforeground=WHITE,
            font=(FONT, 10, "bold"),
            relief="flat",
            cursor="hand2",
            padx=12,
            pady=10,
            bd=0
        )

        btn.bind(
            "<Enter>",
            lambda event: btn.config(bg=ACCENT)
        )

        btn.bind(
            "<Leave>",
            lambda event: btn.config(bg=color)
        )

        return btn

    def label(self, parent, text, size=11, color=WHITE, bold=False):
        return tk.Label(
            parent,
            text=text,
            bg=parent.cget("bg"),
            fg=color,
            font=(FONT, max(8, int(size * self.ui_font_size / 11)), "bold" if bold else "normal")
        )

    def make_card(self, parent, padx=15, pady=15):
        return tk.Frame(
            parent,
            bg=CARD,
            highlightbackground="#20365F",
            highlightthickness=1,
            padx=padx,
            pady=pady
        )

    def clear_window(self):
        self.root.unbind_all("<MouseWheel>")

        for widget in self.root.winfo_children():
            widget.destroy()

    # ======================================
    # LOGIN
    # ======================================

    def show_login(self):
        self.clear_window()

        self.root.title("BMI Calculator | Login")

        main = tk.Frame(self.root, bg=BG)
        main.place(relx=0.5, rely=0.5, anchor="center")

        self.label(
            main, "BMI CALCULATOR", 27, ACCENT, True
        ).pack(pady=8)

        self.label(
            main, "Your Personal Health Dashboard",
            11, MUTED
        ).pack(pady=5)

        card = self.make_card(main, 30, 25)
        card.pack(pady=20)

        self.label(
            card, "Welcome Back!", 21, WHITE, True
        ).pack(pady=12)

        self.label(card, "Username", 10, MUTED).pack(anchor="w")

        self.login_username = tk.Entry(
            card, width=34,
            font=(FONT, 11),
            bg=BG, fg=WHITE,
            insertbackground=WHITE,
            relief="flat"
        )
        self.login_username.pack(pady=8, ipady=8)

        self.label(card, "Password", 10, MUTED).pack(anchor="w")

        self.login_password = tk.Entry(
            card, width=34,
            show="*",
            font=(FONT, 11),
            bg=BG, fg=WHITE,
            insertbackground=WHITE,
            relief="flat"
        )
        self.login_password.pack(pady=8, ipady=8)

        self.show_password_var = tk.BooleanVar(value=False)

        tk.Checkbutton(
            card,
            text="Show password",
            variable=self.show_password_var,
            command=self.toggle_password,
            bg=CARD,
            fg=MUTED,
            selectcolor=BG,
            activebackground=CARD,
            activeforeground=WHITE
        ).pack(anchor="w", pady=5)

        self.button(
            card, "LOGIN", self.login
        ).pack(fill="x", pady=10)

        self.button(
            card, "CREATE NEW ACCOUNT",
            self.show_register, CARD2
        ).pack(fill="x", pady=5)

        self.button(
            card, "FORGOT PASSWORD?",
            self.forgot_password, CARD2
        ).pack(fill="x", pady=5)

    def toggle_password(self):
        self.login_password.config(
            show="" if self.show_password_var.get() else "*"
        )

    def login(self):
        username = self.login_username.get().strip()
        password = self.login_password.get()

        if not username or not password:
            messagebox.showwarning(
                "Missing details",
                "Enter your username and password."
            )
            return

        conn = connect_db()
        cur = conn.cursor()

        cur.execute(
            "SELECT id, password, salt FROM users WHERE username=?",
            (username,)
        )

        user = cur.fetchone()
        conn.close()

        if not user:
            messagebox.showerror("Login failed", "Account not found.")
            return

        hashed, _ = hash_password(password, user[2])

        if hashed != user[1]:
            messagebox.showerror("Login failed", "Incorrect password.")
            return

        self.current_user_id = user[0]
        self.current_user = username
        self.load_user_settings()

        self.show_dashboard()

    # ======================================
    # REGISTRATION
    # ======================================

    def show_register(self):
        self.clear_window()

        self.root.title("BMI Calculator | Registration")

        card = self.make_card(self.root, 30, 25)
        card.place(relx=0.5, rely=0.5, anchor="center")

        self.label(
            card, "CREATE ACCOUNT", 22, ACCENT, True
        ).pack(pady=12)

        fields = {}

        for field in ["Username", "Password", "Recovery Code"]:

            self.label(
                card, field, 10, MUTED
            ).pack(anchor="w", pady=(8, 0))

            entry = tk.Entry(
                card,
                width=35,
                font=(FONT, 11),
                bg=BG,
                fg=WHITE,
                insertbackground=WHITE,
                relief="flat",
                show="*" if field != "Username" else ""
            )

            entry.pack(pady=6, ipady=8)
            fields[field] = entry

        def register():

            username = fields["Username"].get().strip()
            password = fields["Password"].get()
            recovery = fields["Recovery Code"].get().strip()

            if not username or not password or not recovery:
                messagebox.showwarning(
                    "Missing details",
                    "Fill in every field."
                )
                return

            if len(password) < 8:
                messagebox.showwarning(
                    "Password",
                    "Use at least 8 characters."
                )
                return

            password_hash, salt = hash_password(password)
            recovery_hash, recovery_salt = hash_password(recovery)

            conn = connect_db()
            cur = conn.cursor()

            try:

                cur.execute("""
                    INSERT INTO users
                    (username, password, salt, recovery_hash,
                     recovery_salt, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    username,
                    password_hash,
                    salt,
                    recovery_hash,
                    recovery_salt,
                    datetime.now().strftime("%d %b %Y")
                ))

                conn.commit()

                messagebox.showinfo(
                    "Success",
                    "Account created successfully!"
                )

                self.show_login()

            except sqlite3.IntegrityError:

                messagebox.showerror(
                    "Error",
                    "Username already exists."
                )

            finally:
                conn.close()

        self.button(
            card, "REGISTER", register
        ).pack(fill="x", pady=12)

        self.button(
            card, "BACK TO LOGIN",
            self.show_login, CARD2
        ).pack(fill="x")

    # ======================================
    # FORGOT PASSWORD
    # ======================================

    def forgot_password(self):

        username = simpledialog.askstring(
            "Forgot Password",
            "Enter your username:"
        )

        if not username:
            return

        conn = connect_db()
        cur = conn.cursor()

        cur.execute(
            """
            SELECT id, recovery_hash, recovery_salt
            FROM users WHERE username=?
            """,
            (username.strip(),)
        )

        user = cur.fetchone()
        conn.close()

        if not user or not user[1] or not user[2]:
            messagebox.showerror(
                "Error",
                "Account or recovery code not found."
            )
            return

        recovery = simpledialog.askstring(
            "Recovery",
            "Enter your recovery code:"
        )

        if recovery is None:
            return

        hashed, _ = hash_password(recovery.strip(), user[2])

        if hashed != user[1]:
            messagebox.showerror(
                "Error",
                "Incorrect recovery code."
            )
            return

        new_password = simpledialog.askstring(
            "New Password",
            "Enter your new password:",
            show="*"
        )

        if not new_password or len(new_password) < 8:
            messagebox.showwarning(
                "Password",
                "Password must contain at least 8 characters."
            )
            return

        new_hash, new_salt = hash_password(new_password)

        conn = connect_db()
        cur = conn.cursor()

        cur.execute(
            "UPDATE users SET password=?, salt=? WHERE id=?",
            (new_hash, new_salt, user[0])
        )

        conn.commit()
        conn.close()

        messagebox.showinfo(
            "Success",
            "Password updated successfully."
        )

    # ======================================
    # DASHBOARD AND NAVIGATION
    # ======================================

    def show_dashboard(self):
        self.clear_window()

        self.root.title("BMI Calculator | Dashboard 2.0")

        self.canvas = tk.Canvas(
            self.root,
            bg=BG,
            highlightthickness=0
        )

        scrollbar = ttk.Scrollbar(
            self.root,
            orient="vertical",
            command=self.canvas.yview
        )

        self.canvas.configure(
            yscrollcommand=scrollbar.set
        )

        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        content = tk.Frame(self.canvas, bg=BG)

        window_id = self.canvas.create_window(
            (0, 0),
            window=content,
            anchor="nw"
        )

        def update_scroll(event=None):
            self.canvas.configure(
                scrollregion=self.canvas.bbox("all")
            )

            self.canvas.itemconfigure(
                window_id,
                width=self.canvas.winfo_width()
            )

        content.bind("<Configure>", update_scroll)
        self.canvas.bind("<Configure>", update_scroll)

        def mouse_scroll(event):
            self.canvas.yview_scroll(
                int(-1 * (event.delta / 120)),
                "units"
            )

        self.root.bind_all("<MouseWheel>", mouse_scroll)

        # Sidebar
        sidebar = tk.Frame(
            content,
            bg=CARD2,
            width=190
        )

        sidebar.pack(
            side="left",
            fill="y",
            padx=(0, 12)
        )

        sidebar.pack_propagate(False)

        self.label(
            sidebar, "BMI", 29, ACCENT, True
        ).pack(pady=(30, 0))

        self.label(
            sidebar, "CALCULATOR", 11, WHITE, True
        ).pack(pady=(0, 25))

        self.label(
            sidebar, "MAIN MENU", 9, MUTED, True
        ).pack(anchor="w", padx=17, pady=5)

        nav_items = [
            ("⌂   Home", self.home_page),
            ("▦   Calculator", self.calculator_page),
            ("◷   History", self.history_page),
            ("▥   Chart", self.chart_page),
            ("●   Profile", self.profile_page),
            ("🔔   Notifications", self.notifications_page),
            ("▣   Backup & Restore", self.backup_page),
            ("⚙   Settings", self.settings_page),
            ("ⓘ   About", self.about_page)
        ]

        for text, command in nav_items:

            self.button(
                sidebar,
                text,
                command,
                CARD2
            ).pack(fill="x", padx=12, pady=5)

        tk.Frame(
            sidebar,
            bg=CARD2,
            height=1
        ).pack(fill="x", padx=15, pady=18)

        self.label(
            sidebar, "ACCOUNT", 9, MUTED, True
        ).pack(anchor="w", padx=17, pady=5)

        self.button(
            sidebar,
            "Change Password",
            self.change_password,
            "#26345A"
        ).pack(fill="x", padx=12, pady=5)

        self.button(
            sidebar,
            "Logout",
            self.logout,
            "#7F1D35"
        ).pack(fill="x", padx=12, pady=5)

        self.label(
            sidebar,
            "Developed with Python",
            8,
            MUTED
        ).pack(side="bottom", pady=18)

        # Main content
        self.page = tk.Frame(content, bg=BG)

        self.page.pack(
            side="left",
            fill="both",
            expand=True,
            padx=12,
            pady=18
        )

        self.home_page()

    # ======================================
    # COMMON PAGE FUNCTIONS
    # ======================================

    def page_heading(self, title, subtitle):

        self.label(
            self.page,
            title,
            24,
            ACCENT,
            True
        ).pack(anchor="w", pady=(5, 4))

        self.label(
            self.page,
            subtitle,
            10,
            MUTED
        ).pack(anchor="w", pady=(0, 18))

    def clear_page(self):

        for widget in self.page.winfo_children():
            widget.destroy()

        if self.canvas:
            self.canvas.yview_moveto(0)

    def get_history(self):

        conn = connect_db()
        cur = conn.cursor()

        cur.execute("""
            SELECT date, weight, height, bmi
            FROM bmi_history
            WHERE user_id=?
            ORDER BY id DESC
        """, (self.current_user_id,))

        records = cur.fetchall()
        conn.close()

        return records

    def get_account_date(self):

        conn = connect_db()
        cur = conn.cursor()

        cur.execute(
            "SELECT created_at FROM users WHERE id=?",
            (self.current_user_id,)
        )

        result = cur.fetchone()
        conn.close()

        return result[0] if result else "Unavailable"

    # ======================================
    # DASHBOARD HOME 2.0
    # ======================================

    def home_page(self):

        self.clear_page()

        self.page_heading(
            "Dashboard",
            "Your personal health overview"
        )

        records = self.get_history()
        total = len(records)

        latest = records[0][3] if records else None

        # Welcome banner
        welcome = tk.Frame(
            self.page,
            bg=CARD2,
            highlightbackground=ACCENT,
            highlightthickness=1,
            padx=24,
            pady=24
        )

        welcome.pack(fill="x", pady=10)

        self.label(
            welcome,
            f"Welcome back, {self.current_user}!",
            23,
            WHITE,
            True
        ).pack(anchor="w")

        self.label(
            welcome,
            "Welcome to your upgraded BMI dashboard.",
            11,
            ACCENT
        ).pack(anchor="w", pady=7)

        self.label(
            welcome,
            "Your records and account information are available here.",
            10,
            WHITE
        ).pack(anchor="w")

        # Statistics heading
        self.label(
            self.page,
            "OVERVIEW",
            13,
            WHITE,
            True
        ).pack(anchor="w", pady=(22, 8))

        stats = tk.Frame(self.page, bg=BG)
        stats.pack(fill="x")

        stat_data = [
            ("TOTAL CALCULATIONS", str(total), ACCENT),
            (
                "LATEST BMI",
                f"{latest:.2f}" if latest is not None else "--",
                GREEN
            ),
            ("ACCOUNT STATUS", "ACTIVE", ACCENT)
        ]

        for heading, value, color in stat_data:

            card = self.make_card(stats, 14, 18)

            card.pack(
                side="left",
                fill="both",
                expand=True,
                padx=5,
                pady=5
            )

            self.label(
                card,
                heading,
                9,
                MUTED,
                True
            ).pack(anchor="w")

            self.label(
                card,
                value,
                21,
                color,
                True
            ).pack(anchor="w", pady=10)

            tk.Frame(
                card,
                bg=color,
                height=3
            ).pack(fill="x", pady=(5, 0))

        # Account date
        date_card = self.make_card(self.page)
        date_card.pack(fill="x", pady=10)

        self.label(
            date_card,
            "ACCOUNT INFORMATION",
            10,
            ACCENT,
            True
        ).pack(anchor="w")

        self.label(
            date_card,
            "Member since: " + self.get_account_date(),
            11,
            WHITE
        ).pack(anchor="w", pady=7)

        # Dashboard notifications
        notifications = self.get_notifications()

        self.label(
            self.page,
            f"NOTIFICATIONS  ({len(notifications)})",
            13,
            WHITE,
            True
        ).pack(anchor="w", pady=(20, 8))

        notification_card = self.make_card(self.page, 18, 15)
        notification_card.pack(fill="x", pady=5)

        for item in notifications[:3]:
            item_frame = tk.Frame(notification_card, bg=CARD)
            item_frame.pack(fill="x", pady=7)

            self.label(
                item_frame,
                item["title"],
                10,
                item["color"],
                True
            ).pack(anchor="w")

            self.label(
                item_frame,
                item["message"],
                9,
                MUTED
            ).pack(anchor="w", pady=(3, 0))

        self.button(
            notification_card,
            "VIEW ALL NOTIFICATIONS",
            self.notifications_page,
            CARD2
        ).pack(fill="x", pady=(8, 0))

        # Recent activity
        self.label(
            self.page,
            "RECENT ACTIVITY",
            13,
            WHITE,
            True
        ).pack(anchor="w", pady=(20, 8))

        activity = self.make_card(self.page, 18, 16)
        activity.pack(fill="x", pady=5)

        if records:

            for record in records[:5]:

                date, weight, height, bmi = record

                row = tk.Frame(activity, bg=CARD)
                row.pack(fill="x", pady=9)

                left = tk.Frame(row, bg=CARD)
                left.pack(side="left", fill="x", expand=True)

                self.label(
                    left,
                    date,
                    10,
                    MUTED
                ).pack(anchor="w")

                self.label(
                    left,
                    f"Weight: {weight:.2f} kg",
                    10,
                    WHITE
                ).pack(anchor="w", pady=3)

                self.label(
                    row,
                    f"{bmi:.2f}",
                    14,
                    ACCENT,
                    True
                ).pack(side="right", padx=8)

                tk.Frame(
                    activity,
                    bg="#20365F",
                    height=1
                ).pack(fill="x")

        else:

            self.label(
                activity,
                "No recent activity yet.",
                11,
                MUTED
            ).pack(anchor="w", pady=8)

            self.label(
                activity,
                "Your saved calculations will appear here.",
                10,
                MUTED
            ).pack(anchor="w")

        # Quick actions
        self.label(
            self.page,
            "QUICK ACTIONS",
            13,
            WHITE,
            True
        ).pack(anchor="w", pady=(20, 8))

        quick = self.make_card(self.page, 18, 15)
        quick.pack(fill="x", pady=5)

        self.button(
            quick,
            "OPEN BMI CALCULATOR",
            self.calculator_page
        ).pack(fill="x", pady=5)

        self.button(
            quick,
            "VIEW HISTORY",
            self.history_page,
            CARD2
        ).pack(fill="x", pady=5)

        self.button(
            quick,
            "VIEW CHART",
            self.chart_page,
            CARD2
        ).pack(fill="x", pady=5)

        self.button(
            quick,
            "MY PROFILE",
            self.profile_page,
            CARD2
        ).pack(fill="x", pady=5)

        # Footer
        self.label(
            self.page,
            "BMI is a screening measure, not a diagnosis. "
            "For teenagers, interpretation requires age- and "
            "sex-specific growth charts.",
            9,
            MUTED
        ).pack(anchor="w", pady=18)

    # ======================================
    # CALCULATOR
    # ======================================

    def calculator_page(self):

        self.clear_page()

        self.page_heading(
            "BMI Calculator",
            "Enter your measurements"
        )

        card = self.make_card(self.page, 22, 20)
        card.pack(fill="x", pady=8)

        self.label(
            card, "Weight", 11, WHITE, True
        ).pack(anchor="w")

        weight_row = tk.Frame(card, bg=CARD)
        weight_row.pack(fill="x", pady=7)

        self.weight_entry = tk.Entry(
            weight_row,
            font=(FONT, 12),
            bg=BG,
            fg=WHITE,
            insertbackground=WHITE,
            relief="flat"
        )

        self.weight_entry.pack(
            side="left",
            fill="x",
            expand=True,
            ipady=9
        )

        self.weight_unit = ttk.Combobox(
            weight_row,
            values=["kg", "lbs"],
            state="readonly",
            width=8
        )

        self.weight_unit.set("kg")
        self.weight_unit.pack(side="left", padx=8, ipady=5)

        self.label(
            card, "Height", 11, WHITE, True
        ).pack(anchor="w", pady=(15, 0))

        height_row = tk.Frame(card, bg=CARD)
        height_row.pack(fill="x", pady=7)

        self.height_entry = tk.Entry(
            height_row,
            font=(FONT, 12),
            bg=BG,
            fg=WHITE,
            insertbackground=WHITE,
            relief="flat"
        )

        self.height_entry.pack(
            side="left",
            fill="x",
            expand=True,
            ipady=9
        )

        self.height_unit = ttk.Combobox(
            height_row,
            values=["cm", "feet"],
            state="readonly",
            width=8
        )

        self.height_unit.set("cm")
        self.height_unit.pack(side="left", padx=8, ipady=5)

        self.inches_entry = tk.Entry(
            card,
            font=(FONT, 11),
            bg=BG,
            fg=WHITE,
            insertbackground=WHITE,
            relief="flat"
        )

        self.inches_entry.insert(
            0, "Additional inches (optional)"
        )

        self.inches_entry.pack(fill="x", pady=7, ipady=7)

        self.height_unit.bind(
            "<<ComboboxSelected>>",
            self.height_unit_changed
        )

        self.button(
            card,
            "CALCULATE BMI",
            self.calculate_bmi
        ).pack(fill="x", pady=(15, 5))

        self.button(
            card,
            "CLEAR INPUTS",
            self.clear_inputs,
            CARD2
        ).pack(fill="x", pady=5)

        self.result_card = self.make_card(self.page)
        self.result_card.pack(fill="x", pady=10)

        self.label(
            self.result_card,
            "YOUR RESULT",
            15,
            ACCENT,
            True
        ).pack(anchor="w")

        self.result_label = self.label(
            self.result_card,
            "--",
            24,
            WHITE,
            True
        )

        self.result_label.pack(pady=12)

        self.result_note = self.label(
            self.result_card,
            "Enter your measurements and calculate.",
            10,
            MUTED
        )

        self.result_note.pack()

    def height_unit_changed(self, event=None):

        if self.height_unit.get() == "feet":

            self.inches_entry.pack(
                fill="x",
                pady=7,
                ipady=7
            )

        else:
            self.inches_entry.pack_forget()

    def clear_inputs(self):

        self.weight_entry.delete(0, tk.END)
        self.height_entry.delete(0, tk.END)

        self.inches_entry.delete(0, tk.END)
        self.inches_entry.insert(
            0, "Additional inches (optional)"
        )

        self.result_label.config(text="--")

        self.result_note.config(
            text="Enter your measurements and calculate."
        )

    def calculate_bmi(self):

        try:

            weight = float(self.weight_entry.get())
            height = float(self.height_entry.get())

            if weight <= 0 or height <= 0:
                raise ValueError

            if self.weight_unit.get() == "lbs":
                weight *= 0.45359237

            if self.height_unit.get() == "cm":

                height /= 100

            else:

                inches_text = self.inches_entry.get().strip()

                if inches_text and inches_text != "Additional inches (optional)":

                    inches = float(inches_text)

                    if inches < 0 or inches >= 12:
                        raise ValueError

                else:
                    inches = 0

                height = (height * 12 + inches) * 0.0254

            if height <= 0:
                raise ValueError

            bmi = weight / (height ** 2)

            date = datetime.now().strftime(
                "%d %b %Y %I:%M %p"
            )

            conn = connect_db()
            cur = conn.cursor()

            cur.execute("""
                INSERT INTO bmi_history
                (user_id, date, weight, height, bmi)
                VALUES (?, ?, ?, ?, ?)
            """, (
                self.current_user_id,
                date,
                round(weight, 2),
                round(height, 2),
                round(bmi, 2)
            ))

            conn.commit()
            conn.close()

            self.result_label.config(
                text=f"{bmi:.2f}"
            )

            self.result_note.config(
                text="Calculation saved successfully."
            )

            messagebox.showinfo(
                "Calculation Complete",
                f"Your BMI value is {bmi:.2f}\n\n"
                "BMI is a screening measure, not a diagnosis. "
                "Teen interpretation requires age- and sex-specific "
                "growth charts."
            )

        except ValueError:

            messagebox.showerror(
                "Invalid Input",
                "Please enter valid positive numbers for weight and height."
            )

    # ======================================
    # HISTORY
    # ======================================

    def history_page(self):
        self.clear_page()

        self.page_heading(
            "Calculation History",
            "Search, filter, sort and manage your saved records"
        )

        card = self.make_card(self.page, 18, 18)
        card.pack(fill="both", expand=True, pady=8)

        self.label(card, "SEARCH BY DATE", 10, MUTED, True).pack(anchor="w")

        search_row = tk.Frame(card, bg=CARD)
        search_row.pack(fill="x", pady=(5, 12))

        self.history_search = tk.Entry(
            search_row, font=(FONT, 10), bg=BG, fg=WHITE,
            insertbackground=WHITE, relief="flat"
        )
        self.history_search.pack(
            side="left", fill="x", expand=True, ipady=9
        )
        self.history_search.insert(0, "Search date (e.g. 23 Dec 2026)")
        self.history_search.config(fg=MUTED)

        def clear_search_placeholder(event):
            if self.history_search.get() == "Search date (e.g. 23 Dec 2026)":
                self.history_search.delete(0, tk.END)
                self.history_search.config(fg=WHITE)

        def restore_search_placeholder(event):
            if not self.history_search.get().strip():
                self.history_search.insert(
                    0, "Search date (e.g. 23 Dec 2026)"
                )
                self.history_search.config(fg=MUTED)

        self.history_search.bind("<FocusIn>", clear_search_placeholder)
        self.history_search.bind("<FocusOut>", restore_search_placeholder)

        self.label(
            card, "DATE RANGE (YYYY-MM-DD)", 10, MUTED, True
        ).pack(anchor="w")

        date_row = tk.Frame(card, bg=CARD)
        date_row.pack(fill="x", pady=(5, 10))

        self.history_from = tk.Entry(
            date_row, font=(FONT, 10), bg=BG, fg=WHITE,
            insertbackground=WHITE, relief="flat"
        )
        self.history_from.pack(
            side="left", fill="x", expand=True, ipady=8, padx=(0, 5)
        )
        self.history_from.insert(0, "From date")

        self.history_to = tk.Entry(
            date_row, font=(FONT, 10), bg=BG, fg=WHITE,
            insertbackground=WHITE, relief="flat"
        )
        self.history_to.pack(
            side="left", fill="x", expand=True, ipady=8, padx=(5, 0)
        )
        self.history_to.insert(0, "To date")

        for entry, placeholder in (
            (self.history_from, "From date"),
            (self.history_to, "To date")
        ):
            entry.config(fg=MUTED)

            def focus_in(event, widget=entry, hint=placeholder):
                if widget.get() == hint:
                    widget.delete(0, tk.END)
                    widget.config(fg=WHITE)

            def focus_out(event, widget=entry, hint=placeholder):
                if not widget.get().strip():
                    widget.insert(0, hint)
                    widget.config(fg=MUTED)

            entry.bind("<FocusIn>", focus_in)
            entry.bind("<FocusOut>", focus_out)

        sort_row = tk.Frame(card, bg=CARD)
        sort_row.pack(fill="x", pady=(0, 10))

        self.label(sort_row, "SORT:", 10, MUTED, True).pack(side="left")

        self.history_sort = ttk.Combobox(
            sort_row,
            values=["Newest first", "Oldest first"],
            state="readonly",
            width=16
        )
        self.history_sort.set("Newest first")
        self.history_sort.pack(side="left", padx=8)

        self.history_count = self.label(
            sort_row, "0 records", 9, MUTED
        )
        self.history_count.pack(side="right")

        columns = ("Date", "Weight (kg)", "Height (m)", "BMI")
        tree = ttk.Treeview(
            card, columns=columns, show="headings", height=11,
            selectmode="browse"
        )
        self.history_tree = tree

        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, anchor="center", width=130)

        tree.pack(fill="both", expand=True, pady=8)

        def get_date_value(date_text):
            return datetime.strptime(
                date_text, "%d %b %Y %I:%M %p"
            )

        def refresh_history(show_errors=True):
            search_text = self.history_search.get().strip().lower()
            if search_text == "search date (e.g. 23 dec 2026)":
                search_text = ""

            from_text = self.history_from.get().strip()
            to_text = self.history_to.get().strip()

            if from_text == "From date":
                from_text = ""
            if to_text == "To date":
                to_text = ""

            try:
                from_date = (
                    datetime.strptime(from_text, "%Y-%m-%d").date()
                    if from_text else None
                )
                to_date = (
                    datetime.strptime(to_text, "%Y-%m-%d").date()
                    if to_text else None
                )
            except ValueError:
                if show_errors:
                    messagebox.showwarning(
                        "Invalid date",
                        "Enter dates in YYYY-MM-DD format, "
                        "for example 2026-12-23."
                    )
                return

            if from_date and to_date and from_date > to_date:
                if show_errors:
                    messagebox.showwarning(
                        "Invalid range",
                        "The From date cannot be later than the To date."
                    )
                return

            conn = connect_db()
            cur = conn.cursor()
            cur.execute("""
                SELECT id, date, weight, height, bmi
                FROM bmi_history
                WHERE user_id=?
            """, (self.current_user_id,))
            records = cur.fetchall()
            conn.close()

            filtered = []
            for record in records:
                record_id, date_text, weight, height, bmi = record

                try:
                    record_date = get_date_value(date_text).date()
                except ValueError:
                    continue

                if search_text and search_text not in date_text.lower():
                    continue
                if from_date and record_date < from_date:
                    continue
                if to_date and record_date > to_date:
                    continue

                filtered.append(record)

            reverse_order = self.history_sort.get() == "Newest first"
            filtered.sort(
                key=lambda item: get_date_value(item[1]),
                reverse=reverse_order
            )

            for item in tree.get_children():
                tree.delete(item)

            for record_id, date_text, weight, height, bmi in filtered:
                tree.insert(
                    "", "end",
                    iid=str(record_id),
                    values=(
                        date_text,
                        f"{weight:.2f}",
                        f"{height:.2f}",
                        f"{bmi:.2f}"
                    )
                )

            self.history_count.config(
                text=f"{len(filtered)} of {len(records)} records"
            )

        def reset_filters():
            self.history_search.delete(0, tk.END)
            self.history_search.insert(
                0, "Search date (e.g. 23 Dec 2026)"
            )
            self.history_search.config(fg=MUTED)

            self.history_from.delete(0, tk.END)
            self.history_from.insert(0, "From date")
            self.history_from.config(fg=MUTED)

            self.history_to.delete(0, tk.END)
            self.history_to.insert(0, "To date")
            self.history_to.config(fg=MUTED)

            self.history_sort.set("Newest first")
            refresh_history()

        def delete_selected():
            selected = tree.selection()
            if not selected:
                messagebox.showinfo(
                    "Select a record",
                    "Please select a history record to delete."
                )
                return

            confirm = messagebox.askyesno(
                "Delete record",
                "Delete the selected history record? This cannot be undone."
            )
            if not confirm:
                return

            conn = connect_db()
            cur = conn.cursor()
            cur.execute(
                "DELETE FROM bmi_history WHERE id=? AND user_id=?",
                (int(selected[0]), self.current_user_id)
            )
            conn.commit()
            conn.close()

            refresh_history()
            messagebox.showinfo(
                "Deleted", "The selected record has been deleted."
            )

        action_row = tk.Frame(card, bg=CARD)
        action_row.pack(fill="x", pady=(5, 0))

        self.button(
            action_row, "APPLY FILTERS", refresh_history
        ).pack(side="left", fill="x", expand=True, padx=3)

        self.button(
            action_row, "RESET", reset_filters, CARD2
        ).pack(side="left", fill="x", expand=True, padx=3)

        self.button(
            action_row, "DELETE SELECTED", delete_selected, "#7F1D35"
        ).pack(side="left", fill="x", expand=True, padx=3)

        self.button(
            card, "EXPORT HISTORY TO CSV", self.export_history
        ).pack(fill="x", pady=(10, 5))

        self.button(
            card, "GENERATE PDF REPORT", self.export_pdf_report, GREEN
        ).pack(fill="x", pady=5)

        self.button(
            card, "CLEAR ALL HISTORY", self.clear_history, "#7F1D35"
        ).pack(fill="x", pady=5)

        self.history_sort.bind(
            "<<ComboboxSelected>>",
            lambda event: refresh_history()
        )
        self.history_search.bind(
            "<KeyRelease>",
            lambda event: refresh_history(show_errors=False)
        )

        refresh_history()

    def export_pdf_report(self):
        """Export the signed-in user's saved records to a PDF report."""
        if not REPORTLAB_AVAILABLE:
            messagebox.showerror(
                "PDF library required",
                "The PDF feature needs ReportLab.\n\n"
                "Open Command Prompt and run:\n"
                "python -m pip install reportlab\n\n"
                "Then restart the BMI Calculator."
            )
            return

        records = self.get_history()
        if not records:
            messagebox.showinfo(
                "No history",
                "There are no saved calculations to include in a PDF report."
            )
            return

        safe_username = "".join(
            ch if ch.isalnum() or ch in "-_" else "_"
            for ch in (self.current_user or "user")
        )
        path = filedialog.asksaveasfilename(
            title="Save BMI History PDF",
            defaultextension=".pdf",
            filetypes=[("PDF Files", "*.pdf")],
            initialfile=f"{safe_username}_bmi_report.pdf"
        )
        if not path:
            return

        try:
            document = SimpleDocTemplate(
                path,
                pagesize=A4,
                rightMargin=36,
                leftMargin=36,
                topMargin=42,
                bottomMargin=42
            )
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle(
                "ReportTitle",
                parent=styles["Title"],
                textColor=colors.HexColor("#1D4ED8"),
                alignment=TA_CENTER,
                spaceAfter=8
            )
            subtitle_style = ParagraphStyle(
                "ReportSubtitle",
                parent=styles["Normal"],
                textColor=colors.HexColor("#475569"),
                alignment=TA_CENTER,
                spaceAfter=18
            )

            story = [
                Paragraph("BMI CALCULATOR", title_style),
                Paragraph("Personal Calculation History Report", subtitle_style),
                Paragraph(f"<b>Account:</b> {self.current_user}", styles["Normal"]),
                Paragraph(
                    f"<b>Report generated:</b> {datetime.now().strftime('%d %b %Y, %I:%M %p')}",
                    styles["Normal"]
                ),
                Paragraph(f"<b>Total saved records:</b> {len(records)}", styles["Normal"]),
                Spacer(1, 16)
            ]

            table_data = [["Date", "Weight (kg)", "Height (m)", "BMI"]]
            for date_text, weight, height, bmi in records:
                table_data.append([
                    str(date_text),
                    f"{float(weight):.2f}",
                    f"{float(height):.2f}",
                    f"{float(bmi):.2f}"
                ])

            report_table = Table(
                table_data,
                colWidths=[210, 95, 95, 75],
                repeatRows=1
            )
            report_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1D4ED8")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (1, 1), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EFF6FF")]),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]))
            story.append(report_table)
            story.append(Spacer(1, 18))
            story.append(Paragraph(
                "<b>Important:</b> BMI is a screening measure, not a diagnosis. "
                "For children and teenagers, BMI is interpreted using age- and "
                "sex-specific growth charts by a qualified healthcare professional. "
                "This report lists saved measurements only and does not provide "
                "a medical assessment.",
                styles["Normal"]
            ))

            document.build(story)
            messagebox.showinfo(
                "PDF created",
                f"Your PDF report was saved successfully:\n{path}"
            )
        except Exception as error:
            messagebox.showerror(
                "PDF export failed",
                f"Could not create the PDF report.\n\n{error}"
            )

    def export_history(self):

        records = self.get_history()

        if not records:

            messagebox.showinfo(
                "History",
                "No history available to export."
            )
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")],
            initialfile="bmi_history.csv"
        )

        if not path:
            return

        with open(
            path,
            "w",
            newline="",
            encoding="utf-8"
        ) as file:

            writer = csv.writer(file)

            writer.writerow([
                "Date",
                "Weight (kg)",
                "Height (m)",
                "BMI"
            ])

            writer.writerows(records)

        messagebox.showinfo(
            "Export",
            "History exported successfully."
        )

    def clear_history(self):

        confirm = messagebox.askyesno(
            "Confirm",
            "Are you sure you want to clear your BMI history?"
        )

        if not confirm:
            return

        conn = connect_db()
        cur = conn.cursor()

        cur.execute(
            "DELETE FROM bmi_history WHERE user_id=?",
            (self.current_user_id,)
        )

        conn.commit()
        conn.close()

        messagebox.showinfo(
            "Success",
            "History cleared."
        )

        self.history_page()

    # ======================================
    # CHART
    # ======================================

    def chart_page(self):

        self.clear_page()

        self.page_heading(
            "BMI History Chart",
            "Visual overview of your saved records"
        )

        records = list(reversed(self.get_history()))

        if not records:

            self.label(
                self.page,
                "No history available. Calculate BMI first.",
                12,
                MUTED
            ).pack(pady=30)

            return

        values = [row[3] for row in records]
        numbers = list(range(1, len(values) + 1))

        fig, ax = plt.subplots(figsize=(8, 4))

        fig.patch.set_facecolor(CARD)
        ax.set_facecolor(CARD)

        ax.plot(
            numbers,
            values,
            marker="o",
            linewidth=2.5,
            color=ACCENT
        )

        ax.set_title(
            "BMI History",
            color=WHITE,
            fontsize=14
        )

        ax.set_xlabel(
            "Calculation Number",
            color=WHITE
        )

        ax.set_ylabel(
            "BMI Value",
            color=WHITE
        )

        ax.tick_params(colors=WHITE)
        ax.grid(alpha=0.2, color=ACCENT)

        for spine in ax.spines.values():
            spine.set_color("#334B73")

        fig.tight_layout()

        chart_canvas = FigureCanvasTkAgg(
            fig,
            master=self.page
        )

        chart_canvas.draw()

        chart_canvas.get_tk_widget().pack(
            fill="both",
            expand=True,
            pady=10
        )

        plt.close(fig)

    # ======================================
    # PROFILE
    # ======================================

    def profile_page(self):

        self.clear_page()

        self.page_heading(
            "My Profile",
            "Your account information"
        )

        card = self.make_card(self.page, 25, 20)
        card.pack(fill="x", pady=8)

        conn = connect_db()
        cur = conn.cursor()

        cur.execute(
            "SELECT username, created_at, id FROM users WHERE id=?",
            (self.current_user_id,)
        )

        user = cur.fetchone()
        conn.close()

        if not user:
            messagebox.showerror(
                "Error",
                "User account could not be found."
            )
            return

        details = [
            ("Username", user[0]),
            ("Account ID", str(user[2])),
            ("Account Created", user[1]),
            ("Account Status", "Active"),
            ("Security", "Password Protected")
        ]

        for heading, value in details:

            self.label(
                card,
                heading,
                10,
                MUTED
            ).pack(anchor="w", pady=(9, 2))

            self.label(
                card,
                value,
                13,
                WHITE,
                True
            ).pack(anchor="w")

        self.button(
            card,
            "EDIT USERNAME",
            self.edit_username
        ).pack(fill="x", pady=15)

    def edit_username(self):

        new_name = simpledialog.askstring(
            "Edit Username",
            "Enter your new username:"
        )

        if not new_name:
            return

        new_name = new_name.strip()

        if not new_name:
            return

        conn = connect_db()
        cur = conn.cursor()

        try:

            cur.execute(
                "UPDATE users SET username=? WHERE id=?",
                (new_name, self.current_user_id)
            )

            conn.commit()
            self.current_user = new_name

            messagebox.showinfo(
                "Success",
                "Username updated."
            )

            self.profile_page()

        except sqlite3.IntegrityError:

            messagebox.showerror(
                "Error",
                "Username already exists."
            )

        finally:
            conn.close()

    # ======================================
    # CHANGE PASSWORD
    # ======================================

    def change_password(self):

        old_password = simpledialog.askstring(
            "Change Password",
            "Enter your current password:",
            show="*"
        )

        if old_password is None:
            return

        conn = connect_db()
        cur = conn.cursor()

        cur.execute(
            "SELECT password, salt FROM users WHERE id=?",
            (self.current_user_id,)
        )

        user = cur.fetchone()

        if not user:
            conn.close()
            return

        hashed, _ = hash_password(
            old_password,
            user[1]
        )

        if hashed != user[0]:

            conn.close()

            messagebox.showerror(
                "Error",
                "Current password is incorrect."
            )

            return

        new_password = simpledialog.askstring(
            "New Password",
            "Enter your new password:",
            show="*"
        )

        if not new_password or len(new_password) < 8:

            conn.close()

            messagebox.showwarning(
                "Password",
                "New password must contain at least 8 characters."
            )

            return

        new_hash, new_salt = hash_password(new_password)

        cur.execute(
            "UPDATE users SET password=?, salt=? WHERE id=?",
            (new_hash, new_salt, self.current_user_id)
        )

        conn.commit()
        conn.close()

        messagebox.showinfo(
            "Success",
            "Password changed successfully."
        )

    # ======================================
    # NOTIFICATIONS
    # ======================================

    def get_notifications(self):
        """Build useful account and app notices without interpreting BMI values."""
        records = self.get_history()
        notifications = []

        notifications.append({
            "title": "Welcome to your BMI Calculator",
            "message": f"You are signed in as {self.current_user}. Your dashboard is ready.",
            "color": ACCENT
        })

        if records:
            latest_date = records[0][0]
            notifications.append({
                "title": "Calculation history updated",
                "message": f"You have {len(records)} saved calculation(s). Latest entry: {latest_date}.",
                "color": GREEN
            })
        else:
            notifications.append({
                "title": "No saved calculations yet",
                "message": "Your calculation history will appear here after you save your first entry.",
                "color": ACCENT
            })

        notifications.append({
            "title": "Database backup reminder",
            "message": "Create backups regularly from the Backup & Restore page to keep a separate copy of your records.",
            "color": ACCENT
        })

        notifications.append({
            "title": "Your data is stored locally",
            "message": "Your account and calculation records are stored in the BMI Calculator database on this computer.",
            "color": MUTED
        })

        return notifications

    def notifications_page(self):
        self.clear_page()

        notifications = self.get_notifications()

        self.page_heading(
            "Notifications",
            "Helpful updates about your account and BMI Calculator"
        )

        summary = self.make_card(self.page, 18, 16)
        summary.pack(fill="x", pady=(0, 12))

        self.label(
            summary,
            f"{len(notifications)} NOTIFICATIONS",
            12,
            ACCENT,
            True
        ).pack(anchor="w")

        self.label(
            summary,
            "These messages update automatically based on your saved records.",
            9,
            MUTED
        ).pack(anchor="w", pady=(5, 0))

        for index, item in enumerate(notifications, start=1):
            card = self.make_card(self.page, 18, 15)
            card.pack(fill="x", pady=6)

            header = tk.Frame(card, bg=CARD)
            header.pack(fill="x")

            self.label(
                header,
                f"{index:02d}  {item['title']}",
                11,
                item["color"],
                True
            ).pack(anchor="w")

            self.label(
                card,
                item["message"],
                10,
                WHITE
            ).pack(anchor="w", pady=(8, 0))

        self.button(
            self.page,
            "REFRESH NOTIFICATIONS",
            self.notifications_page,
            CARD2
        ).pack(fill="x", pady=(12, 5))

        self.label(
            self.page,
            "Note: Notifications are informational and do not provide medical advice or interpret BMI results.",
            9,
            MUTED
        ).pack(anchor="w", pady=12)

    # ======================================
    # DATABASE BACKUP & RESTORE
    # ======================================

    def backup_page(self):

        self.clear_page()

        self.page_heading(
            "Backup & Restore",
            "Create a copy of your database or restore a previous backup"
        )

        card = self.make_card(self.page, 25, 22)
        card.pack(fill="x", pady=8)

        self.label(
            card,
            "DATABASE BACKUP",
            15,
            ACCENT,
            True
        ).pack(anchor="w", pady=(3, 8))

        self.label(
            card,
            "Save your user accounts and BMI history into a separate SQLite file.",
            10,
            MUTED
        ).pack(anchor="w", pady=(0, 12))

        self.button(
            card,
            "CREATE DATABASE BACKUP",
            self.backup_database,
            GREEN
        ).pack(fill="x", pady=5)

        tk.Frame(card, bg="#20365F", height=1).pack(fill="x", pady=18)

        self.label(
            card,
            "RESTORE DATABASE",
            15,
            ACCENT,
            True
        ).pack(anchor="w", pady=(3, 8))

        self.label(
            card,
            "Restore a previously created backup. This replaces the current database, including all accounts and BMI records.",
            10,
            MUTED
        ).pack(anchor="w", pady=(0, 12))

        self.button(
            card,
            "RESTORE FROM BACKUP",
            self.restore_database,
            RED
        ).pack(fill="x", pady=5)

        note = self.make_card(self.page, 18, 14)
        note.pack(fill="x", pady=10)

        self.label(
            note,
            "IMPORTANT",
            11,
            ACCENT,
            True
        ).pack(anchor="w", pady=(0, 5))

        self.label(
            note,
            "Keep backup files in a safe location. Restoring an older backup can remove accounts and records added after that backup was created.",
            10,
            MUTED
        ).pack(anchor="w")

    def backup_database(self):

        backup_path = filedialog.asksaveasfilename(
            title="Save Database Backup",
            defaultextension=".db",
            filetypes=[("SQLite Database", "*.db"), ("All Files", "*.*")],
            initialfile="bmi_users_backup.db"
        )

        if not backup_path:
            return

        if os.path.abspath(backup_path) == os.path.abspath(DB_NAME):
            messagebox.showwarning(
                "Choose Another File",
                "Please choose a different file name. The backup must not overwrite the active database."
            )
            return

        try:
            source = sqlite3.connect(DB_NAME)
            destination = sqlite3.connect(backup_path)

            with destination:
                source.backup(destination)

            destination.close()
            source.close()

            messagebox.showinfo(
                "Backup Complete",
                "Your database backup was created successfully."
            )

        except sqlite3.Error as error:
            try:
                source.close()
            except Exception:
                pass
            try:
                destination.close()
            except Exception:
                pass

            messagebox.showerror(
                "Backup Failed",
                f"Could not create the backup.\n\nDetails: {error}"
            )

    def restore_database(self):

        backup_path = filedialog.askopenfilename(
            title="Choose Database Backup",
            filetypes=[("SQLite Database", "*.db"), ("All Files", "*.*")]
        )

        if not backup_path:
            return

        if os.path.abspath(backup_path) == os.path.abspath(DB_NAME):
            messagebox.showwarning(
                "Choose a Backup File",
                "Select a separate backup file, not the active database."
            )
            return

        try:
            # Validate the selected file before changing the current database.
            check_conn = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
            check_cur = check_conn.cursor()

            check_cur.execute("PRAGMA integrity_check")
            integrity = check_cur.fetchone()

            check_cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
            tables = {row[0] for row in check_cur.fetchall()}
            check_conn.close()

            required_tables = {"users", "bmi_history"}

            if not integrity or integrity[0] != "ok" or not required_tables.issubset(tables):
                messagebox.showerror(
                    "Invalid Backup",
                    "The selected file is not a valid BMI Calculator database backup."
                )
                return

        except sqlite3.Error as error:
            messagebox.showerror(
                "Invalid Backup",
                f"Could not read the selected backup.\n\nDetails: {error}"
            )
            return

        confirm = messagebox.askyesno(
            "Confirm Restore",
            "Restoring this backup will replace ALL current accounts and BMI history.\n\n"
            "Any data added after the backup was created may be lost.\n\n"
            "Do you want to continue?"
        )

        if not confirm:
            return

        try:
            source = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
            destination = sqlite3.connect(DB_NAME)

            source.backup(destination)

            destination.close()
            source.close()

            # Check whether the currently logged-in account exists in the restored file.
            check_conn = connect_db()
            check_cur = check_conn.cursor()
            check_cur.execute(
                "SELECT username FROM users WHERE id=?",
                (self.current_user_id,)
            )
            restored_user = check_cur.fetchone()
            check_conn.close()

            if restored_user:
                self.current_user = restored_user[0]
                messagebox.showinfo(
                    "Restore Complete",
                    "Backup restored successfully. Your dashboard will refresh now."
                )
                self.show_dashboard()
            else:
                messagebox.showinfo(
                    "Restore Complete",
                    "Backup restored successfully. Please log in using an account from the restored backup."
                )
                self.current_user = None
                self.current_user_id = None
                self.show_login()

        except sqlite3.Error as error:
            try:
                source.close()
            except Exception:
                pass
            try:
                destination.close()
            except Exception:
                pass

            messagebox.showerror(
                "Restore Failed",
                f"Could not restore the selected backup.\n\nDetails: {error}"
            )

    # ======================================
    # SETTINGS
    # ======================================

    def load_user_settings(self):
        global BG, CARD, CARD2, BLUE, ACCENT, WHITE, MUTED, GREEN, RED
        conn = connect_db()
        cur = conn.cursor()
        cur.execute(
            "SELECT theme, font_size FROM user_settings WHERE user_id=?",
            (self.current_user_id,)
        )
        row = cur.fetchone()
        if row:
            self.selected_theme, self.selected_font_size = row
        else:
            self.selected_theme, self.selected_font_size = "Dark", "Medium"
            cur.execute(
                "INSERT OR IGNORE INTO user_settings (user_id, theme, font_size) VALUES (?, ?, ?)",
                (self.current_user_id, self.selected_theme, self.selected_font_size)
            )
            conn.commit()
        conn.close()
        globals().update(THEMES.get(self.selected_theme, THEMES["Dark"]))
        self.ui_font_size = {"Small": 10, "Medium": 11, "Large": 13}.get(self.selected_font_size, 11)
        self.root.configure(bg=BG)
        self.setup_styles()

    def save_user_settings(self):
        if not self.current_user_id:
            return
        conn = connect_db()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO user_settings (user_id, theme, font_size)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                theme=excluded.theme,
                font_size=excluded.font_size
        """, (self.current_user_id, self.selected_theme, self.selected_font_size))
        conn.commit()
        conn.close()

    def settings_page(self):
        self.clear_page()
        self.page_heading(
            "Settings",
            "Customize the appearance and reading experience of your dashboard"
        )

        card = self.make_card(self.page, 24, 22)
        card.pack(fill="x", pady=8)
        self.label(card, "APPEARANCE", 14, ACCENT, True).pack(anchor="w", pady=(2, 12))
        self.label(card, "Choose application theme", 11, WHITE, True).pack(anchor="w")

        theme_var = tk.StringVar(value=self.selected_theme)
        theme_row = tk.Frame(card, bg=CARD)
        theme_row.pack(fill="x", pady=8)
        for value in ("Dark", "Light"):
            tk.Radiobutton(
                theme_row, text=value, variable=theme_var, value=value,
                bg=CARD, fg=WHITE, selectcolor=CARD2,
                activebackground=CARD, activeforeground=ACCENT,
                font=(FONT, 10)
            ).pack(side="left", padx=(0, 22))

        tk.Frame(card, bg=CARD2, height=1).pack(fill="x", pady=15)
        self.label(card, "READABILITY", 14, ACCENT, True).pack(anchor="w", pady=(0, 10))
        self.label(card, "Choose label and text size", 11, WHITE, True).pack(anchor="w")

        font_var = tk.StringVar(value=self.selected_font_size)
        font_row = tk.Frame(card, bg=CARD)
        font_row.pack(fill="x", pady=8)
        for value in ("Small", "Medium", "Large"):
            tk.Radiobutton(
                font_row, text=value, variable=font_var, value=value,
                bg=CARD, fg=WHITE, selectcolor=CARD2,
                activebackground=CARD, activeforeground=ACCENT,
                font=(FONT, 10)
            ).pack(side="left", padx=(0, 22))

        preview = self.make_card(self.page, 18, 14)
        preview.pack(fill="x", pady=8)
        self.label(preview, "PREVIEW", 10, ACCENT, True).pack(anchor="w")
        self.label(preview, "This is how your dashboard text will appear.", 12, WHITE).pack(anchor="w", pady=6)
        self.label(
            self.page,
            "Your preferences are saved to your account on this computer and loaded next time you log in.",
            9, MUTED
        ).pack(anchor="w", pady=8)

        def apply_settings():
            self.selected_theme = theme_var.get()
            self.selected_font_size = font_var.get()
            globals().update(THEMES[self.selected_theme])
            self.ui_font_size = {"Small": 10, "Medium": 11, "Large": 13}[self.selected_font_size]
            self.root.configure(bg=BG)
            self.setup_styles()
            self.save_user_settings()
            messagebox.showinfo("Settings Saved", "Your preferences have been saved.")
            self.show_dashboard()

        def reset_settings():
            theme_var.set("Dark")
            font_var.set("Medium")
            apply_settings()

        self.button(self.page, "SAVE SETTINGS", apply_settings, GREEN).pack(fill="x", pady=(12, 6))
        self.button(self.page, "RESET TO DEFAULT", reset_settings, CARD2).pack(fill="x", pady=5)

    # ======================================
    # ABOUT
    # ======================================

    def about_page(self):

        self.clear_page()

        self.page_heading(
            "About This Project",
            "Project information and technologies"
        )

        card = self.make_card(self.page, 25, 20)
        card.pack(fill="x", pady=8)

        self.label(
            card,
            "BMI CALCULATOR",
            19,
            ACCENT,
            True
        ).pack(anchor="w", pady=8)

        self.label(
            card,
            "A Python desktop application developed using Tkinter.",
            11,
            WHITE
        ).pack(anchor="w", pady=5)

        self.label(
            card,
            "TECHNOLOGIES USED",
            13,
            ACCENT,
            True
        ).pack(anchor="w", pady=(15, 5))

        for technology in [
            "Python",
            "Tkinter",
            "SQLite Database",
            "Matplotlib",
            "CSV File Handling",
            "ReportLab PDF Generation",
            "User Preferences (SQLite)"
        ]:

            self.label(
                card,
                "• " + technology,
                11,
                MUTED
            ).pack(anchor="w", pady=3)

        self.label(
            card,
            "BMI is a screening measurement, not a diagnosis. "
            "Teen BMI interpretation requires age- and sex-specific "
            "growth charts.",
            10,
            MUTED
        ).pack(anchor="w", pady=15)

    # ======================================
    # LOGOUT
    # ======================================

    def logout(self):

        confirm = messagebox.askyesno(
            "Logout",
            "Are you sure you want to log out?"
        )

        if confirm:

            self.current_user = None
            self.current_user_id = None

            self.show_login()


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    setup_database()

    root = tk.Tk()

    app = BMICalculator(root)

    root.mainloop()
