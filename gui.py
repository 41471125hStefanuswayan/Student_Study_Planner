import os
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import messagebox, ttk
from PIL import Image, ImageTk

import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from tkcalendar import Calendar, DateEntry

from database import (
    add_task,
    calculate_task_xp,
    complete_daily_challenge,
    get_challenge_skip_count,
    get_current_monster,
    get_daily_challenges,
    get_monster_rewards,
    get_dashboard_stats,
    get_player_stats,
    get_subject_stats,
    get_task_history,
    get_tasks,
    get_weekly_monsters,
    move_task_to_history,
    skip_daily_challenge,
    update_highest_level,
)


# =========================
# RETRO RPG COLOR THEME
# =========================

# PIXEL ARCADE RPG PALETTE
BG = "#100F1F"           # Deep night background
SIDEBAR = "#19162B"      # Dark arcade sidebar
PANEL = "#25213D"        # Main pixel panels
PANEL_LIGHT = "#302A49"  # Inner panels
BORDER = "#574A78"       # Pixel-style outlines

PURPLE = "#9B6DFF"       # Arcade purple
PURPLE_DARK = "#6546B5"  # Pressed / inactive purple

GOLD = "#FFD166"         # XP, coins and rewards
MINT = "#5CE1B6"         # Completed / success
PINK = "#FF6B9D"         # Overdue / danger
BLUE = "#5CC8FF"         # Information

TEXT = "#F4F0FF"         # Main text
TEXT_MUTED = "#B9B1D9"   # Secondary text

# Keep the old name so existing page layouts remain compatible.
LIGHT_BG = BG

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UI_ASSET_DIR = os.path.join(BASE_DIR, "assets", "ui")

MONSTER_IMAGES = {
    1: os.path.join(BASE_DIR, "assets", "monsters", "slime.png"),
    2: os.path.join(BASE_DIR, "assets", "monsters", "goblin.png"),
    3: os.path.join(BASE_DIR, "assets", "monsters", "dragon.png")
}

# =========================
# GAME CONFIG
# =========================

# (level, nama, xp_awal, xp_akhir)
LEVELS = [
    (1, "Beginner", 0, 200),
    (2, "Learner", 200, 400),
    (3, "Achiever", 400, 700),
    (4, "Expert", 700, 1000),
    (5, "Master", 1000, None),
]

LEVEL_REWARDS = [
    {"level": 1, "name": "Beginner Badge", "icon": "★",
     "description": "Your journey starts here!"},
    {"level": 2, "name": "Focus Badge", "icon": "◆",
     "description": "You are building good study habits."},
    {"level": 3, "name": "Achiever Trophy", "icon": "🏆",
     "description": "You are making great progress!"},
    {"level": 4, "name": "Expert Medal", "icon": "🏅",
     "description": "Your dedication is paying off."},
    {"level": 5, "name": "Master Trophy", "icon": "👑",
     "description": "You have reached the highest level!"},
]

MONSTER_PREVIEW_REWARDS = {
    1: ("Slime Guardian Badge",
        "A badge awarded for defeating the Slime Guardian."),
    2: ("Goblin Warrior Title",
        "An exclusive title awarded for defeating the Goblin Warrior."),
    3: ("Dragon Slayer Trophy",
        "A prestigious trophy for defeating the Ancient Dragon."),
}

MONSTER_ICONS = {1: "🟢", 2: "👹", 3: "🐉"}


def get_level_info(total_xp):
    """Kembalikan tuple level (nomor, nama, xp_awal, xp_akhir) sesuai total XP."""
    current = LEVELS[0]
    for level in LEVELS:
        if total_xp >= level[2]:
            current = level
    return current


class StudyPlannerApp:

    def __init__(self, root):
        self.root = root
        self.root.title("Student Study Planner")
        self.root.geometry("1300x750")
        self.root.minsize(1000, 600)
        self.root.configure(bg=BG)
        self.setup_theme()
        self.ui_images = {}  # Keep PhotoImage references alive.

        # =========================
        # MAIN CONTAINER
        # =========================
        self.main_container = tk.Frame(self.root, bg=BG)
        self.main_container.pack(fill="both", expand=True)

        # =========================
        # SIDEBAR
        # =========================
        self.sidebar = tk.Frame(self.main_container, bg=SIDEBAR, width=220)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # =========================
        # SCROLLABLE CONTENT AREA
        # =========================
        self.content_container = tk.Frame(self.main_container, bg=BG)
        self.content_container.pack(side="right", fill="both", expand=True)

        self.content_canvas = tk.Canvas(
            self.content_container, bg=BG, highlightthickness=0
        )
        self.content_canvas.pack(side="left", fill="both", expand=True)

        self.content_scrollbar = ttk.Scrollbar(
            self.content_container,
            orient="vertical",
            command=self.content_canvas.yview,
        )
        self.content_scrollbar.pack(side="right", fill="y")

        self.content_canvas.configure(
            yscrollcommand=self.content_scrollbar.set
        )

        # Frame inside canvas
        self.content_area = tk.Frame(self.content_canvas, bg=BG)
        self.content_window = self.content_canvas.create_window(
            (0, 0), window=self.content_area, anchor="nw"
        )

        # Update scrollable area when content changes
        self.content_area.bind("<Configure>", self.update_scroll_region)

        # Make inner frame width follow canvas width
        self.content_canvas.bind("<Configure>", self.resize_content)

        # Mouse wheel scrolling
        self.content_canvas.bind("<Enter>", self.bind_mousewheel)
        self.content_canvas.bind("<Leave>", self.unbind_mousewheel)

        self.create_sidebar()
        self.show_page("Dashboard")

    # ==================================
    # SIDEBAR & THEME
    # ==================================

    def load_ui_image(self, relative_path, size=None):
        """Load and cache a PNG UI asset so Tkinter keeps its image reference."""
        cache_key = (relative_path, size)
        if cache_key not in self.ui_images:
            image_path = os.path.join(UI_ASSET_DIR, relative_path)
            image = Image.open(image_path).convert("RGBA")
            if size:
                image = image.resize(size, Image.Resampling.NEAREST)
            self.ui_images[cache_key] = ImageTk.PhotoImage(image)
        return self.ui_images[cache_key]

    def create_pixel_panel(self, parent, width, height):
        """Create a fixed-size pixel-art panel and return (outer, inner)."""
        outer = tk.Frame(parent, bg=PANEL, width=width, height=height)
        outer.pack_propagate(False)

        panel_image = Image.open(
            os.path.join(UI_ASSET_DIR, "panels", "pixel_panel.png")
        ).convert("RGBA")
        panel_image = panel_image.resize((width, height), Image.Resampling.NEAREST)
        panel_photo = ImageTk.PhotoImage(panel_image)
        self.ui_images[("panel", width, height)] = panel_photo

        background = tk.Label(outer, image=panel_photo, bd=0, bg=PANEL)
        background.place(x=0, y=0, relwidth=1, relheight=1)
        background.lower()

        inner = tk.Frame(outer, bg=PANEL)
        inner.place(x=9, y=9, width=max(1, width - 18), height=max(1, height - 18))
        return outer, inner

    def create_sidebar(self):

        tk.Label(
            self.sidebar,
            text="STUDY PLANNER",
            font=("Consolas", 16, "bold"),
            fg=GOLD,
            bg=SIDEBAR,
        ).pack(pady=(30, 5))

        tk.Label(
            self.sidebar,
            text="Your Personal Study Plan",
            font=("Consolas", 9),
            fg=TEXT_MUTED,
            bg=SIDEBAR,
        ).pack(pady=(0, 30))

        menu_items = [
            ("Dashboard", "dashboard"),
            ("Missions", "missions"),
            ("Challenge", "challenge"),
            ("Calendar", "calendar"),
            ("Rewards", "rewards"),
            ("Analytics", "analytics"),
            ("History", "history"),
        ]

        self.nav_buttons = {}
        self.nav_button_images = {}

        for page_name, icon_name in menu_items:
            normal_image = self.load_ui_image(
                os.path.join("buttons", "nav_normal.png"), size=(192, 44)
            )
            hover_image = self.load_ui_image(
                os.path.join("buttons", "nav_hover.png"), size=(192, 44)
            )
            selected_image = self.load_ui_image(
                os.path.join("buttons", "nav_selected.png"), size=(192, 44)
            )
            icon_image = self.load_ui_image(
                os.path.join("icons", f"{icon_name}.png"), size=(24, 24)
            )

            button = tk.Canvas(
                self.sidebar, width=192, height=44,
                bg=SIDEBAR, highlightthickness=0, cursor="hand2"
            )
            button.pack(padx=12, pady=3)
            bg_item = button.create_image(0, 0, anchor="nw", image=normal_image)
            button.create_image(18, 22, anchor="center", image=icon_image)
            button.create_text(
                48, 22, anchor="w", text=page_name,
                font=("Consolas", 11, "bold"), fill=TEXT_MUTED
            )
            self.nav_buttons[page_name] = button
            self.nav_button_images[page_name] = {
                "normal": normal_image,
                "hover": hover_image,
                "selected": selected_image,
                "background_item": bg_item,
            }

            button.bind(
                "<Button-1>",
                lambda event, name=page_name: self.show_page(name)
            )
            button.bind(
                "<Enter>",
                lambda event, name=page_name: self.set_nav_state(name, "hover")
            )
            button.bind(
                "<Leave>",
                lambda event, name=page_name: self.set_nav_state(
                    name, "selected" if getattr(self, "current_page", None) == name else "normal"
                )
            )

        # SIDEBAR DECORATION
        decoration_path = os.path.join(
            UI_ASSET_DIR,
            "sidebar",
            "sidebar_decoration.png"
        )

        if os.path.exists(decoration_path):

            decoration = Image.open(decoration_path).convert("RGBA")

            decoration = decoration.resize(
                (270, 215),
                Image.Resampling.LANCZOS
            )

            self.sidebar_decoration_image = ImageTk.PhotoImage(
                decoration
            )

            decoration_label = tk.Label(
                self.sidebar,
                image=self.sidebar_decoration_image,
                bg=SIDEBAR,
                bd=0
            )

            decoration_label.pack(
                side="bottom",
                pady=(0, 15)
            )

    def set_nav_state(self, page_name, state):
        """Switch the sidebar button's pixel-art background state."""
        button = self.nav_buttons.get(page_name)
        images = self.nav_button_images.get(page_name)
        if button and images:
            button.itemconfigure(
                images["background_item"], image=images[state]
            )

    def setup_theme(self):

        style = ttk.Style()

        # Use a theme that supports custom colors
        style.theme_use("clam")

        style.configure(
            "TLabel",
            background=BG,
            foreground=TEXT,
            font=("Consolas", 10),
        )

        style.configure(
            "TButton",
            background=PURPLE_DARK,
            foreground=TEXT,
            font=("Consolas", 10, "bold"),
            padding=(12, 8),
            borderwidth=0,
        )
        style.map(
            "TButton",
            background=[("active", PURPLE), ("pressed", "#6D43D8")],
            foreground=[("disabled", TEXT_MUTED)],
        )

        style.configure(
            "TEntry",
            fieldbackground=PANEL_LIGHT,
            foreground=TEXT,
            insertcolor=TEXT,
            padding=7,
        )

        style.configure(
            "TCombobox",
            fieldbackground=PANEL_LIGHT,
            background=PANEL,
            foreground=TEXT,
            arrowcolor=GOLD,
            padding=6,
        )

        style.configure(
            "Treeview",
            background=PANEL,
            foreground=TEXT,
            fieldbackground=PANEL,
            rowheight=32,
            font=("Consolas", 9),
        )
        style.configure(
            "Treeview.Heading",
            background=SIDEBAR,
            foreground=GOLD,
            font=("Consolas", 10, "bold"),
            padding=8,
        )
        style.map(
            "Treeview",
            background=[("selected", PURPLE_DARK)],
            foreground=[("selected", TEXT)],
        )

        style.configure(
            "Horizontal.TProgressbar",
            background=MINT,
            troughcolor=PANEL_LIGHT,
            bordercolor=BORDER,
            thickness=15,
        )

        style.configure(
            "TLabelframe",
            background=PANEL,
            bordercolor=BORDER,
        )
        style.configure(
            "TLabelframe.Label",
            background=PANEL,
            foreground=GOLD,
            font=("Consolas", 10, "bold"),
        )

    # ==================================
    # SCROLLING
    # ==================================

    def update_scroll_region(self, event=None):
        self.content_canvas.configure(
            scrollregion=self.content_canvas.bbox("all")
        )

    def resize_content(self, event):
        self.content_canvas.itemconfig(self.content_window, width=event.width)

    def bind_mousewheel(self, event=None):
        self.content_canvas.bind_all("<MouseWheel>", self.on_mousewheel)

        # Linux scrolling
        self.content_canvas.bind_all("<Button-4>", self.on_mousewheel_linux)
        self.content_canvas.bind_all("<Button-5>", self.on_mousewheel_linux)

    def unbind_mousewheel(self, event=None):
        self.content_canvas.unbind_all("<MouseWheel>")
        self.content_canvas.unbind_all("<Button-4>")
        self.content_canvas.unbind_all("<Button-5>")

    def on_mousewheel(self, event):
        self.content_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def on_mousewheel_linux(self, event):
        if event.num == 4:
            self.content_canvas.yview_scroll(-1, "units")
        elif event.num == 5:
            self.content_canvas.yview_scroll(1, "units")

    # ==================================
    # PAGE NAVIGATION
    # ==================================

    def show_page(self, page_name):

        # Clear previous content
        for widget in self.content_area.winfo_children():
            widget.destroy()

        # Kembali ke atas setiap pindah halaman
        self.content_canvas.yview_moveto(0)

        self.current_page = page_name

        # Update sidebar button appearance
        for name in self.nav_buttons:
            self.set_nav_state(
                name, "selected" if name == page_name else "normal"
            )

        # Set background sesuai halaman
        self.set_page_background(page_name)

        pages = {
            "Dashboard": self.create_dashboard_page,
            "Missions": self.create_missions_page,
            "Challenge": self.create_challenge_page,
            "Calendar": self.create_calendar_page,
            "Analytics": self.create_analytics_page,
            "Rewards": self.create_rewards_page,
            "History": self.create_history_page,
        }

        builder = pages.get(page_name)

        if builder:
            builder()
            self.root.after_idle(self.resize_page_background)
            return

        # Fallback untuk halaman yang belum tersedia
        tk.Label(
            self.content_area,
            text=page_name,
            font=("Consolas", 24, "bold"),
            fg=TEXT,
            bg=BG,
        ).pack(anchor="w", padx=25, pady=(25, 15))

        tk.Label(
            self.content_area,
            text=f"{page_name} Page",
            font=("Consolas", 16),
            fg=TEXT_MUTED,
            bg=BG,
        ).pack(pady=50)

    # ==================================
    # DASHBOARD PAGE
    # ==================================

    def create_dashboard_page(self):

        dashboard = self.content_area

        # WELCOME SECTION
        welcome_frame = tk.Frame(dashboard, bg=BG)
        welcome_frame.pack(fill="x", padx=25, pady=(20, 20))

        tk.Label(
            welcome_frame,
            text="Welcome back!",
            font=("Consolas", 24, "bold"),
            fg=TEXT,
            bg=LIGHT_BG,
        ).pack(anchor="w")

        tk.Label(
            welcome_frame,
            text="Let's make today productive and complete your missions!",
            font=("Consolas", 11),
            fg=TEXT_MUTED,
            bg=LIGHT_BG,
        ).pack(anchor="w", pady=(5, 0))

        # STATISTICS CARDS
        stats_frame = tk.Frame(dashboard, bg=BG)
        stats_frame.pack(fill="x", padx=25, pady=10)
        stats_frame.columnconfigure((0, 1), weight=1)

        self.stat_values = {}

        card_data = [
            ("Total Missions", "total", PURPLE_DARK),
            ("Completed", "completed", "#267F70"),
            ("Pending", "pending", "#315E91"),
            ("Overdue", "overdue", "#963F60"),
        ]

        for i, (title, key, color) in enumerate(card_data):
            card = tk.Frame(stats_frame, bg=color, height=115)
            card.grid(row=i // 2, column=i % 2, padx=8, pady=8, sticky="nsew")
            card.grid_propagate(False)

            tk.Label(
                card, text=title, font=("Consolas", 11), fg="white", bg=color
            ).pack(anchor="w", padx=18, pady=(15, 5))

            value_label = tk.Label(
                card, text="0", font=("Consolas", 25, "bold"), fg="white", bg=color
            )
            value_label.pack(anchor="w", padx=18)

            self.stat_values[key] = value_label

        # XP PROGRESS SECTION
        xp_frame = tk.LabelFrame(
            dashboard,
            text="Your Gamification Progress",
            font=("Consolas", 12, "bold"),
            bg=PANEL,
            fg=TEXT,
            padx=18,
            pady=3,
        )
        xp_frame.pack(fill="x", pady=15)

        self.level_label = tk.Label(
            xp_frame,
            text="Level 1 - Beginner",
            font=("Consolas", 13, "bold"),
            bg=PANEL,
            fg=GOLD,
        )
        self.level_label.pack(anchor="w")

        self.xp_label = tk.Label(
            xp_frame,
            text="0 / 200 XP",
            font=("Consolas", 10),
            bg=PANEL,
            fg=TEXT_MUTED,
        )
        self.xp_label.pack(anchor="w", pady=(5, 8))

        xp_progress_frame = tk.Frame(xp_frame, bg=PANEL)
        xp_progress_frame.pack(fill="x")

        self.xp_progress = ttk.Progressbar(
            xp_progress_frame,
            orient="horizontal",
            mode="determinate",
            maximum=200,
            value=0,
        )
        self.xp_progress.pack(side="left", fill="x", expand=True, padx=(0, 10))

        # Reward icon (gambar jika ada, emoji jika tidak)
        reward_path = os.path.join(
            os.path.dirname(__file__), "assets", "reward.png"
        )

        if os.path.exists(reward_path):
            self.reward_image = tk.PhotoImage(file=reward_path).subsample(4, 4)
            self.reward_icon = tk.Label(
                xp_progress_frame, image=self.reward_image, bg=PANEL
            )
        else:
            self.reward_icon = tk.Label(
                xp_progress_frame, text="🎁", font=("Consolas", 22), bg=PANEL
            )

        self.reward_icon.pack(side="right")

        self.xp_message = tk.Label(
            xp_frame,
            text="Complete missions to earn XP and unlock rewards!",
            font=("Consolas", 9),
            bg=PANEL,
            fg=TEXT_MUTED,
        )
        self.xp_message.pack(anchor="w", pady=(8, 0))

        # BOTTOM SECTION
        bottom_frame = tk.Frame(dashboard, bg=BG)
        bottom_frame.pack(fill="both", expand=True, padx=25, pady=10)
        bottom_frame.columnconfigure((0, 1), weight=1)
        bottom_frame.rowconfigure(0, weight=1)

        # Subject statistics
        subject_frame = tk.LabelFrame(
            bottom_frame,
            text="Tasks by Subject",
            font=("Consolas", 11, "bold"),
            bg=PANEL,
            fg=TEXT,
            padx=15,
            pady=10,
        )
        subject_frame.grid(row=0, column=0, padx=(0, 8), sticky="nsew")

        subject_container = tk.Frame(subject_frame, bg=PANEL)
        subject_container.pack(fill="both", expand=True)

        self.subject_canvas = tk.Canvas(
            subject_container, bg=PANEL, highlightthickness=0
        )
        subject_scrollbar = ttk.Scrollbar(
            subject_container,
            orient="vertical",
            command=self.subject_canvas.yview,
        )
        self.subject_canvas.configure(yscrollcommand=subject_scrollbar.set)

        subject_scrollbar.pack(side="right", fill="y")
        self.subject_canvas.pack(side="left", fill="both", expand=True)

        self.subject_display = tk.Frame(self.subject_canvas, bg=PANEL)
        self.subject_canvas_window = self.subject_canvas.create_window(
            (0, 0), window=self.subject_display, anchor="nw"
        )

        self.subject_display.bind(
            "<Configure>",
            lambda event: self.subject_canvas.configure(
                scrollregion=self.subject_canvas.bbox("all")
            ),
        )
        self.subject_canvas.bind(
            "<Configure>",
            lambda event: self.subject_canvas.itemconfig(
                self.subject_canvas_window, width=event.width
            ),
        )

        # Productivity overview
        overview_frame = tk.LabelFrame(
            bottom_frame,
            text="Productivity Overview",
            font=("Consolas", 11, "bold"),
            bg=PANEL,
            fg=TEXT,
            padx=15,
            pady=10,
        )
        overview_frame.grid(row=0, column=1, padx=(8, 0), sticky="nsew")

        self.completion_label = tk.Label(
            overview_frame,
            text="Completion Rate: 0%",
            font=("Consolas", 14, "bold"),
            bg=PANEL,
            fg=GOLD,
        )
        self.completion_label.pack(anchor="w", pady=10)

        self.dashboard_progress = ttk.Progressbar(
            overview_frame,
            orient="horizontal",
            mode="determinate",
            maximum=100,
            value=0,
        )
        self.dashboard_progress.pack(fill="x", pady=5)

        self.productivity_text = tk.Label(
            overview_frame,
            text="Keep completing your missions!",
            font=("Consolas", 10),
            bg=PANEL,
            fg=TEXT_MUTED,
            wraplength=300,
            justify="left",
        )
        self.productivity_text.pack(anchor="w", pady=10)

        # Load real database statistics
        self.update_dashboard_page()

    def update_xp_progress(self):

        player = get_player_stats()
        total_xp = player["total_xp"]

        level_number, level_name, level_start, level_end = get_level_info(
            total_xp
        )

        # Check whether the player has reached a new level
        if level_number > player["highest_level"]:
            update_highest_level(level_number)

            messagebox.showinfo(
                "LEVEL UP!",
                f"Congratulations!\n\n"
                f"You reached Level {level_number} - {level_name}!\n\n"
                f"Your new reward is now unlocked!\n"
                f"Keep completing missions to earn more rewards!",
            )

        self.level_label.config(text=f"Level {level_number} - {level_name}")

        if level_end is None:
            # Maximum level reached
            self.xp_label.config(text=f"{total_xp} XP - Maximum Level!")
            self.xp_progress["maximum"] = 100
            self.xp_progress["value"] = 100
            message = "Congratulations! You have reached Master!"

        else:
            current_level_xp = total_xp - level_start
            required_xp = level_end - level_start
            progress = current_level_xp / required_xp * 100

            self.xp_label.config(
                text=f"{current_level_xp} / {required_xp} XP  |  Total: {total_xp} XP"
            )
            self.xp_progress["maximum"] = required_xp
            self.xp_progress["value"] = current_level_xp

            remaining_xp = level_end - total_xp

            if progress >= 80:
                message = f"Almost there! Only {remaining_xp} XP to the next level!"
            elif progress >= 40:
                message = "Great progress! Keep completing your missions!"
            else:
                message = "Keep going! Every completed mission brings you closer!"

        self.xp_message.config(text=message)

    def update_dashboard_page(self):

        stats = get_dashboard_stats()
        subjects = get_subject_stats()

        self.update_xp_progress()

        for key, label in self.stat_values.items():
            label.config(text=str(stats[key]))

        completion = stats["completion_rate"]

        self.completion_label.config(text=f"Completion Rate: {completion}%")
        self.dashboard_progress["value"] = completion

        if stats["total"] == 0:
            message = "Add your first mission to get started!"
        elif completion >= 80:
            message = "Excellent work! Keep up the great progress!"
        elif completion >= 50:
            message = "You're making progress. Keep going!"
        else:
            message = "Keep working on your missions. You can do it!"

        self.productivity_text.config(text=message)

        # Clear previous subject statistics
        for widget in self.subject_display.winfo_children():
            widget.destroy()

        if subjects:
            for subject, count in subjects.items():
                row = tk.Frame(self.subject_display, bg=PANEL)
                row.pack(fill="x", pady=5)

                tk.Label(
                    row, text=subject, font=("Consolas", 10),
                    bg=PANEL, fg=TEXT_MUTED,
                ).pack(side="left")

                tk.Label(
                    row, text=str(count), font=("Consolas", 10, "bold"),
                    bg=PANEL, fg=GOLD,
                ).pack(side="right")
        else:
            tk.Label(
                self.subject_display,
                text="No subject data available yet.",
                font=("Consolas", 10),
                bg=PANEL,
                fg=TEXT_MUTED,
            ).pack(anchor="w", pady=10)

    # ==================================
    # MISSIONS PAGE
    # ==================================

    def create_missions_page(self):

        self.left_frame = tk.Frame(self.content_area, bg=BG)
        self.left_frame.pack(fill="both", expand=True, padx=25, pady=20)

        heading_frame = tk.Frame(self.left_frame, bg=BG)
        heading_frame.pack(fill="x", pady=(0, 15))

        tk.Label(
            heading_frame,
            text="Your Missions",
            font=("Consolas", 23, "bold"),
            fg=TEXT,
            bg=BG,
        ).pack(anchor="w")

        tk.Label(
            heading_frame,
            text="Manage your assignments and complete your missions!",
            font=("Consolas", 10),
            fg=TEXT_MUTED,
            bg=BG,
        ).pack(anchor="w", pady=(4, 0))

        self.create_input_form()
        self.create_buttons()
        self.create_task_table()

        self.refresh_tasks()

    def create_input_form(self):

        form_frame = ttk.LabelFrame(
            self.left_frame, text="Add New Task", padding=10
        )
        form_frame.pack(fill="x", padx=20, pady=10)

        # Task name
        ttk.Label(form_frame, text="Task Name:").grid(
            row=0, column=0, padx=5, pady=5, sticky="w"
        )
        self.name_entry = ttk.Entry(form_frame, width=25)
        self.name_entry.grid(row=0, column=1, padx=5, pady=5)

        # Subject
        ttk.Label(form_frame, text="Subject:").grid(
            row=0, column=2, padx=5, pady=5, sticky="w"
        )
        self.subject_box = ttk.Combobox(
            form_frame,
            values=["Math", "Physics", "Biology", "Chemistry",
                    "History", "P.E.", "Others"],
            state="readonly",
            width=22,
        )
        self.subject_box.grid(row=0, column=3, padx=5, pady=5)
        self.subject_box.set("Math")
        self.subject_box.bind("<<ComboboxSelected>>", self.check_subject)

        self.custom_subject_entry = ttk.Entry(form_frame, width=25)

        # Deadline
        ttk.Label(form_frame, text="Deadline:").grid(
            row=1, column=0, padx=5, pady=5, sticky="w"
        )
        self.deadline_picker = DateEntry(
            form_frame,
            width=22,
            background="darkblue",
            foreground="white",
            borderwidth=2,
            date_pattern="yyyy-mm-dd",
        )
        self.deadline_picker.grid(row=1, column=1, padx=5, pady=5)

        # Priority
        ttk.Label(form_frame, text="Priority:").grid(
            row=1, column=2, padx=5, pady=5, sticky="w"
        )
        self.priority_box = ttk.Combobox(
            form_frame,
            values=["High", "Medium", "Low"],
            state="readonly",
            width=22,
        )
        self.priority_box.grid(row=1, column=3, padx=5, pady=5)
        self.priority_box.set("Medium")

        ttk.Button(
            form_frame, text="Add Task", command=self.add_new_task
        ).grid(row=2, column=0, columnspan=4, pady=10)

    def check_subject(self, event=None):

        if self.subject_box.get() == "Others":
            self.custom_subject_entry.grid(row=0, column=4, padx=5, pady=5)
            self.custom_subject_entry.focus()
        else:
            self.custom_subject_entry.grid_remove()
            self.custom_subject_entry.delete(0, tk.END)

    def create_task_table(self):

        self.mission_section = tk.Frame(self.left_frame, bg=LIGHT_BG)
        self.mission_section.pack(fill="both", expand=True, padx=20, pady=10)

        tk.Label(
            self.mission_section,
            text="ACTIVE QUESTS",
            font=("Consolas", 16, "bold"),
            fg=GOLD,
            bg=LIGHT_BG,
        ).pack(anchor="w", pady=(0, 10))

        canvas_frame = tk.Frame(self.mission_section, bg=LIGHT_BG)
        canvas_frame.pack(fill="both", expand=True)

        self.mission_canvas = tk.Canvas(
            canvas_frame, bg=LIGHT_BG, highlightthickness=0
        )
        scrollbar = ttk.Scrollbar(
            canvas_frame, orient="vertical", command=self.mission_canvas.yview
        )
        self.mission_canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side="right", fill="y")
        self.mission_canvas.pack(side="left", fill="both", expand=True)

        self.mission_cards_frame = tk.Frame(self.mission_canvas, bg=LIGHT_BG)
        self.mission_window = self.mission_canvas.create_window(
            (0, 0), window=self.mission_cards_frame, anchor="nw"
        )

        self.mission_cards_frame.bind(
            "<Configure>",
            lambda event: self.mission_canvas.configure(
                scrollregion=self.mission_canvas.bbox("all")
            ),
        )
        self.mission_canvas.bind(
            "<Configure>",
            lambda event: self.mission_canvas.itemconfig(
                self.mission_window, width=event.width
            ),
        )

    def create_buttons(self):

        button_frame = tk.Frame(self.left_frame, bg=LIGHT_BG)
        button_frame.pack(pady=10)

        ttk.Button(
            button_frame, text="Refresh", command=self.refresh_tasks
        ).grid(row=0, column=0, padx=5)

        ttk.Button(
            button_frame, text="View History", command=self.show_history
        ).grid(row=0, column=1, padx=5)

        ttk.Button(
            button_frame,
            text="Deadline Tracker",
            command=self.show_deadline_tracker,
        ).grid(row=0, column=2, padx=5)

    def add_new_task(self):

        name = self.name_entry.get().strip()
        subject = self.subject_box.get()

        # Use custom subject if Others is selected
        if subject == "Others":
            subject = self.custom_subject_entry.get().strip()
            if not subject:
                messagebox.showerror(
                    "Input Error", "Please enter your custom subject."
                )
                return

        deadline = self.deadline_picker.get_date().strftime("%Y-%m-%d")
        priority = self.priority_box.get()

        if not name or not subject or not deadline:
            messagebox.showerror(
                "Input Error", "Please fill in all required fields."
            )
            return

        try:
            datetime.strptime(deadline, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror(
                "Date Error",
                "Please enter a valid date in YYYY-MM-DD format.",
            )
            return

        add_task(name, subject, deadline, priority)

        messagebox.showinfo("Success", "Task added successfully!")

        # Clear input fields
        self.name_entry.delete(0, tk.END)
        self.subject_box.set("Math")
        self.custom_subject_entry.delete(0, tk.END)
        self.custom_subject_entry.grid_remove()
        self.deadline_picker.set_date(datetime.today())
        self.priority_box.set("Medium")

        self.refresh_tasks()

    def refresh_tasks(self):

        # Clear previous cards
        for widget in self.mission_cards_frame.winfo_children():
            widget.destroy()

        tasks = get_tasks()

        if not tasks:
            tk.Label(
                self.mission_cards_frame,
                text="NO ACTIVE QUESTS\n\nCreate a new mission to get started!",
                font=("Consolas", 13, "bold"),
                fg=PURPLE,
                bg=LIGHT_BG,
                justify="center",
            ).pack(pady=50)

        else:
            # Two-column layout
            self.mission_cards_frame.grid_columnconfigure(0, weight=1)
            self.mission_cards_frame.grid_columnconfigure(1, weight=1)

            priority_colors = {
                "High": "#FF4F7B",
                "Medium": "#E6A23C",
                "Low": "#35BFA6",
            }

            for index, task in enumerate(tasks):
                task_id, task_name, subject, deadline, priority = task[:5]

                _, display, _, tag = self.calculate_deadline(deadline)

                priority_color = priority_colors.get(priority, "#7568C4")

                # Estimated XP if completed today
                xp_reward = calculate_task_xp(deadline)

                card = tk.Frame(
                    self.mission_cards_frame,
                    bg=PANEL,
                    highlightbackground="#7568C4",
                    highlightthickness=2,
                )
                card.grid(
                    row=index // 2,
                    column=index % 2,
                    padx=8,
                    pady=8,
                    sticky="nsew",
                )

                content = tk.Frame(card, bg=PANEL)
                content.pack(fill="both", expand=True, padx=15, pady=12)

                # Title and priority
                top_frame = tk.Frame(content, bg=PANEL)
                top_frame.pack(fill="x")

                tk.Label(
                    top_frame,
                    text=task_name,
                    font=("Consolas", 12, "bold"),
                    fg="#FFFFFF",
                    bg=PANEL,
                    wraplength=220,
                    justify="left",
                ).pack(side="left", anchor="w")

                tk.Label(
                    top_frame,
                    text=priority.upper(),
                    font=("Consolas", 8, "bold"),
                    fg="#FFFFFF",
                    bg=priority_color,
                    padx=7,
                    pady=4,
                ).pack(side="right")

                tk.Label(
                    content,
                    text=f"SUBJECT: {subject}",
                    font=("Consolas", 9),
                    fg="#AAA5C7",
                    bg=PANEL,
                ).pack(anchor="w", pady=(10, 4))

                tk.Label(
                    content,
                    text=f"DEADLINE: {deadline}",
                    font=("Consolas", 9),
                    fg="#AAA5C7",
                    bg=PANEL,
                ).pack(anchor="w", pady=2)

                deadline_color = (
                    "#FF4F7B" if tag == "overdue"
                    else "#FFD166" if tag == "today"
                    else "#35E0D0"
                )

                tk.Label(
                    content,
                    text=f"STATUS: {display}",
                    font=("Consolas", 9, "bold"),
                    fg=deadline_color,
                    bg=PANEL,
                ).pack(anchor="w", pady=2)

                tk.Label(
                    content,
                    text=f"XP REWARD: +{xp_reward} XP",
                    font=("Consolas", 10, "bold"),
                    fg="#FFD166",
                    bg=PANEL,
                ).pack(anchor="w", pady=(8, 12))

                # Action buttons
                action_frame = tk.Frame(content, bg=PANEL)
                action_frame.pack(fill="x")

                tk.Button(
                    action_frame,
                    text="COMPLETE",
                    font=("Consolas", 8, "bold"),
                    bg="#35BFA6",
                    fg="#11111F",
                    activebackground="#52DCC3",
                    relief="flat",
                    cursor="hand2",
                    command=lambda tid=task_id: self.complete_task_by_id(tid),
                ).pack(side="left", fill="x", expand=True, padx=(0, 4))

                tk.Button(
                    action_frame,
                    text="DELETE",
                    font=("Consolas", 8, "bold"),
                    bg="#FF4F7B",
                    fg="#FFFFFF",
                    activebackground="#FF7295",
                    relief="flat",
                    cursor="hand2",
                    command=lambda tid=task_id: self.delete_task_by_id(tid),
                ).pack(side="left", fill="x", expand=True, padx=(4, 0))

        # Update Dashboard only when currently displayed
        if getattr(self, "current_page", None) == "Dashboard":
            if hasattr(self, "subject_display"):
                self.update_dashboard_page()

    def complete_task_by_id(self, task_id):

        confirm = messagebox.askyesno(
            "Complete Quest",
            "Are you sure you want to complete this quest?",
        )

        if confirm and move_task_to_history(task_id, "Completed"):
            messagebox.showinfo(
                "Quest Completed!", "Congratulations! You earned XP!"
            )
            self.refresh_tasks()

    def delete_task_by_id(self, task_id):

        confirm = messagebox.askyesno(
            "Delete Quest",
            "Are you sure you want to delete this quest?",
        )

        if confirm and move_task_to_history(task_id, "Deleted"):
            self.refresh_tasks()

    def show_history(self):

        history_window = tk.Toplevel(self.root)
        history_window.title("Task History")
        history_window.geometry("1100x450")

        ttk.Label(
            history_window,
            text="TASK HISTORY",
            font=("Consolas", 18, "bold"),
        ).pack(pady=10)

        columns = (
            "History ID",
            "Original Task ID",
            "Name",
            "Subject",
            "Deadline",
            "Priority",
            "Original Status",
            "Action",
            "Action Date",
        )

        history_table = ttk.Treeview(
            history_window, columns=columns, show="headings"
        )

        for column in columns:
            history_table.heading(column, text=column)
            history_table.column(column, width=120, anchor="center")

        history_table.pack(fill="both", expand=True, padx=10, pady=10)

        for item in get_task_history():
            # Hanya 9 kolom pertama (kolom ke-10 adalah XP)
            history_table.insert("", tk.END, values=item[:9])

    def calculate_deadline(self, deadline):

        deadline_date = datetime.strptime(deadline, "%Y-%m-%d").date()
        today = datetime.today().date()
        days_left = (deadline_date - today).days

        if days_left < 0:
            status = "Overdue"
            display = f"Overdue by {abs(days_left)} days"
            tag = "overdue"

        elif days_left == 0:
            status = "Due Today"
            display = "Due Today"
            tag = "today"

        elif days_left <= 7:
            status = "Upcoming"
            display = f"{days_left} days left"
            tag = "upcoming"

        else:
            status = "Later"
            display = f"{days_left} days left"
            tag = ""

        return days_left, display, status, tag

    def show_deadline_tracker(self):

        tracker_window = tk.Toplevel(self.root)
        tracker_window.title("Deadline Tracker")
        tracker_window.geometry("850x450")

        ttk.Label(
            tracker_window,
            text="DEADLINE TRACKER",
            font=("Consolas", 18, "bold"),
        ).pack(pady=15)

        ttk.Label(
            tracker_window,
            text="Overdue Tasks and Upcoming Deadlines",
            font=("Consolas", 10),
        ).pack(pady=5)

        columns = (
            "Task ID",
            "Task Name",
            "Subject",
            "Deadline",
            "Priority",
            "Deadline Status",
        )

        tracker_table = ttk.Treeview(
            tracker_window, columns=columns, show="headings"
        )

        for column in columns:
            tracker_table.heading(column, text=column)
            tracker_table.column(column, width=130, anchor="center")

        tracker_table.pack(fill="both", expand=True, padx=15, pady=15)

        tracker_table.tag_configure("overdue", foreground="red")
        tracker_table.tag_configure("today", foreground="orange")
        tracker_table.tag_configure("upcoming", foreground="green")

        # Sort tasks by deadline
        tasks = sorted(get_tasks(), key=lambda task: task[3])

        found_tasks = 0

        for task in tasks:
            days_left, display, _, tag = self.calculate_deadline(task[3])

            # Show overdue, due today, and next 7 days
            if days_left <= 7:
                tracker_table.insert(
                    "",
                    tk.END,
                    values=(task[0], task[1], task[2], task[3], task[4], display),
                    tags=(tag,) if tag else (),
                )
                found_tasks += 1

        if found_tasks == 0:
            ttk.Label(
                tracker_window,
                text="No urgent deadlines. Great job!",
                foreground="green",
            ).pack(pady=10)

    # ==================================
    # REWARDS PAGE
    # ==================================

    def create_rewards_page(self):

        total_xp = get_player_stats()["total_xp"]
        level = get_level_info(total_xp)

        main_frame = tk.Frame(self.content_area, bg=LIGHT_BG)
        main_frame.pack(fill="both", expand=True, padx=25, pady=25)

        tk.Label(
            main_frame,
            text="Rewards & Achievements",
            font=("Consolas", 25, "bold"),
            fg=TEXT,
            bg=LIGHT_BG,
        ).pack(anchor="w")

        tk.Label(
            main_frame,
            text="Track your progress and unlock rewards as you study!",
            font=("Consolas", 11),
            fg=TEXT_MUTED,
            bg=LIGHT_BG,
        ).pack(anchor="w", pady=(5, 20))

        self._build_progress_card(main_frame, total_xp, level)
        self._build_level_rewards(main_frame, level[0])
        self._build_monster_rewards()

    def _build_progress_card(self, parent, total_xp, level):

        level_number, level_name, level_start, level_end = level

        card = tk.Frame(
            parent,
            bg=PANEL,
            highlightbackground=BORDER,
            highlightthickness=2,
        )
        card.pack(fill="x", pady=(0, 25))

        content = tk.Frame(card, bg=PANEL)
        content.pack(fill="x", padx=25, pady=20)

        tk.Label(
            content,
            text="YOUR CURRENT PROGRESS",
            font=("Consolas", 10, "bold"),
            fg=TEXT_MUTED,
            bg=PANEL,
        ).pack(anchor="w")

        tk.Label(
            content,
            text=f"Level {level_number} - {level_name}",
            font=("Consolas", 21, "bold"),
            fg=GOLD,
            bg=PANEL,
        ).pack(anchor="w", pady=(8, 3))

        tk.Label(
            content,
            text=f"Total Experience: {total_xp} XP",
            font=("Consolas", 12),
            fg=TEXT_MUTED,
            bg=PANEL,
        ).pack(anchor="w")

        if level_end is None:
            progress_value = 100
            progress_text = "Maximum Level Reached!"
        else:
            required_xp = level_end - level_start
            current_xp = total_xp - level_start
            progress_value = current_xp / required_xp * 100
            progress_text = (
                f"{current_xp} / {required_xp} XP "
                f"({level_end - total_xp} XP remaining)"
            )

        ttk.Progressbar(
            content, maximum=100, value=progress_value, length=500
        ).pack(fill="x", pady=(15, 5))

        tk.Label(
            content,
            text=progress_text,
            font=("Consolas", 10),
            fg=TEXT_MUTED,
            bg=PANEL,
        ).pack(anchor="w")

    def _build_level_rewards(self, parent, current_level):

        tk.Label(
            parent,
            text="Level Rewards",
            font=("Consolas", 18, "bold"),
            fg=TEXT,
            bg=LIGHT_BG,
        ).pack(anchor="w", pady=(0, 5))

        tk.Label(
            parent,
            text="Complete missions and level up to unlock new rewards.",
            font=("Consolas", 10),
            fg=TEXT_MUTED,
            bg=LIGHT_BG,
        ).pack(anchor="w", pady=(0, 15))

        grid = tk.Frame(parent, bg=LIGHT_BG)
        grid.pack(fill="x")

        # Konfigurasi kolom cukup sekali, di luar loop
        for column in range(3):
            grid.grid_columnconfigure(column, weight=1, uniform="reward")

        for index, reward in enumerate(LEVEL_REWARDS):
            unlocked = current_level >= reward["level"]

            card = tk.Frame(
                grid,
                bg=PANEL,
                highlightbackground=BORDER if unlocked else BORDER,
                highlightthickness=2,
            )
            card.grid(
                row=index // 3,
                column=index % 3,
                padx=8,
                pady=8,
                sticky="nsew",
            )

            tk.Label(
                card,
                text=reward["icon"],
                font=("Consolas", 30, "bold"),
                fg=PURPLE if unlocked else "#AAAAAA",
                bg=PANEL,
            ).pack(pady=(18, 8))

            tk.Label(
                card,
                text=reward["name"],
                font=("Consolas", 12, "bold"),
                fg=TEXT,
                bg=PANEL,
            ).pack(pady=3)

            tk.Label(
                card,
                text=reward["description"],
                font=("Consolas", 9),
                fg=TEXT_MUTED,
                bg=PANEL,
                wraplength=200,
                justify="center",
            ).pack(padx=10, pady=5)

            tk.Label(
                card,
                text=f"Required: Level {reward['level']}",
                font=("Consolas", 9),
                fg=TEXT_MUTED,
                bg=PANEL,
            ).pack(pady=3)

            tk.Label(
                card,
                text="UNLOCKED" if unlocked else "LOCKED",
                font=("Consolas", 9, "bold"),
                fg="#3A9D72" if unlocked else "#999999",
                bg=PANEL,
            ).pack(pady=(5, 18))

    def load_monster_image(self, stage, size=(180, 180)):

        image_path = MONSTER_IMAGES[stage]

        image = Image.open(image_path).convert("RGBA")

        image = image.resize(
            size,
            Image.Resampling.LANCZOS
        )

        photo = ImageTk.PhotoImage(image)

        return photo

    def _build_monster_rewards(self):

        tk.Label(
            self.content_area,
            text="MONSTER REWARDS",
            font=("Consolas", 16, "bold"),
            fg=GOLD,
            bg=BG,
        ).pack(anchor="w", padx=25, pady=(25, 10))

        tk.Label(
            self.content_area,
            text="Rewards earned by defeating weekly monsters.",
            font=("Consolas", 10),
            fg=TEXT_MUTED,
            bg=BG,
        ).pack(anchor="w", padx=25, pady=(0, 15))

        monster_rewards = get_monster_rewards()

        if not monster_rewards:
            tk.Label(
                self.content_area,
                text="No monster rewards available yet.",
                font=("Consolas", 10),
                fg=TEXT_MUTED,
                bg=BG,
            ).pack(anchor="w", padx=25, pady=10)
            return

        for (_id, stage, name, description, unlocked, _unlocked_at) in monster_rewards:
            frame = tk.Frame(
                self.content_area,
                bg=PANEL,
                highlightbackground=BORDER,
                highlightthickness=2,
            )
            frame.pack(fill="x", padx=25, pady=6)

            info = tk.Frame(frame, bg=PANEL)
            info.pack(side="left", fill="both", expand=True, padx=15, pady=12)

            tk.Label(
                info,
                text=f"MONSTER {stage} REWARD",
                font=("Consolas", 9, "bold"),
                fg=GOLD,
                bg=PANEL,
            ).pack(anchor="w")

            tk.Label(
                info,
                text=name,
                font=("Consolas", 12, "bold"),
                fg=TEXT,
                bg=PANEL,
            ).pack(anchor="w", pady=(4, 2))

            tk.Label(
                info,
                text=description,
                font=("Consolas", 9),
                fg=TEXT_MUTED,
                bg=PANEL,
                wraplength=450,
                justify="left",
            ).pack(anchor="w")

            tk.Label(
                frame,
                text="UNLOCKED" if unlocked else "LOCKED",
                font=("Consolas", 9, "bold"),
                fg=MINT if unlocked else TEXT_MUTED,
                bg=PANEL,
            ).pack(side="right", padx=20)

    # ==================================
    # CHALLENGE PAGE
    # ==================================

    def create_challenge_page(self):

        # PAGE HEADER
        tk.Label(
            self.content_area,
            text="CHALLENGE",
            font=("Consolas", 24, "bold"),
            fg=TEXT,
            bg=BG,
        ).pack(anchor="w", padx=25, pady=(25, 5))

        tk.Label(
            self.content_area,
            text="Defeat weekly monsters by completing daily challenges!",
            font=("Consolas", 10),
            fg=TEXT_MUTED,
            bg=BG,
        ).pack(anchor="w", padx=25, pady=(0, 20))

        # WEEKLY RESET COUNTDOWN
        weekly_timer_label = tk.Label(
            self.content_area,
            text="Weekly Reset: Calculating...",
            font=("Consolas", 10, "bold"),
            fg=GOLD,
            bg=BG,
        )
        weekly_timer_label.pack(anchor="w", padx=25, pady=(0, 10))
        self.update_weekly_countdown(weekly_timer_label)

        self._build_monster_progress()
        self._build_monster_card()
        self._build_daily_challenges()

    def _build_monster_progress(self):

        progress_frame = tk.Frame(self.content_area, bg=BG)
        progress_frame.pack(fill="x", padx=25, pady=(5, 10))

        tk.Label(
            progress_frame,
            text="WEEKLY MONSTER PROGRESS",
            font=("Consolas", 11, "bold"),
            fg=GOLD,
            bg=BG,
        ).pack(anchor="w", pady=(0, 8))

        weekly_monsters = get_weekly_monsters()
        current_monster = get_current_monster()

        monster_progress_frame = tk.Frame(progress_frame, bg=BG)
        monster_progress_frame.pack(fill="x")

        for column in range(3):
            monster_progress_frame.grid_columnconfigure(column, weight=1)

        for monster_data in weekly_monsters:
            (
                monster_id,
                monster_stage,
                monster_name,
                max_hp,
                current_hp,
                defeated,
            ) = monster_data

            if defeated:
                monster_status = "DEFEATED"
                section_color = "#267F70"
            elif current_monster and monster_id == current_monster[0]:
                monster_status = "CURRENT"
                section_color = PURPLE
            else:
                monster_status = "UPCOMING"
                section_color = PANEL_LIGHT

            tk.Button(
                monster_progress_frame,
                text=(
                    f"MONSTER {monster_stage}\n"
                    f"{monster_name}\n"
                    f"{monster_status}"
                ),
                font=("Consolas", 9, "bold"),
                fg=TEXT,
                bg=section_color,
                activebackground=PURPLE_DARK,
                activeforeground=TEXT,
                relief="flat",
                highlightbackground=BORDER,
                highlightthickness=2,
                cursor="hand2",
                padx=5,
                pady=12,
                command=lambda data=monster_data: self.show_monster_preview(data),
            ).grid(row=0, column=monster_stage - 1, padx=4, sticky="ew")

    def _build_monster_card(self):

        monster_card = tk.Frame(
            self.content_area,
            bg=PANEL,
            highlightbackground=BORDER,
            highlightthickness=2,
        )
        monster_card.pack(fill="x", padx=25, pady=10)

        monster = get_current_monster()

        monster_header = tk.Frame(monster_card, bg=PANEL)
        monster_header.pack(fill="x", padx=20, pady=(15, 5))

        tk.Label(
            monster_header,
            text="WEEKLY MONSTER",
            font=("Consolas", 13, "bold"),
            fg=TEXT,
            bg=PANEL,
        ).pack(side="left")

        if not monster:
            tk.Label(
                monster_card, text="🏆", font=("Consolas", 55), fg=GOLD, bg=PANEL
            ).pack(pady=10)

            tk.Label(
                monster_card,
                text="All Monsters Defeated!",
                font=("Consolas", 18, "bold"),
                fg=GOLD,
                bg=PANEL,
            ).pack(pady=(0, 20))
            return

        _, stage, monster_name, max_hp, current_hp, _ = monster

        tk.Label(
            monster_header,
            text=f"MONSTER {stage} / 3",
            font=("Consolas", 9, "bold"),
            fg=GOLD,
            bg=PANEL,
        ).pack(side="right")

        # WEEKLY MONSTER PNG
        try:

            monster_image = self.load_monster_image(
                monster[1],
                size=(150, 150)
            )

            monster_image_label = tk.Label(
                monster_card,
                image=monster_image,
                bg=PANEL
            )

            monster_image_label.image = monster_image

            monster_image_label.pack(pady=10)

        except (FileNotFoundError, OSError, KeyError) as error:

            print(f"Monster image error: {error}")

        tk.Label(
            monster_card,
            text=monster_name,
            font=("Consolas", 19, "bold"),
            fg=TEXT,
            bg=PANEL,
        ).pack(pady=5)

        tk.Label(
            monster_card,
            text=f"HP: {current_hp} / {max_hp}",
            font=("Consolas", 11, "bold"),
            fg=MINT,
            bg=PANEL,
        ).pack(pady=(5, 8))

        # HP progress bar (digambar ulang mengikuti lebar canvas)
        hp_canvas = tk.Canvas(
            monster_card, height=18, bg=PANEL_LIGHT, highlightthickness=0
        )
        hp_canvas.pack(fill="x", padx=25, pady=(0, 20))

        hp_ratio = max(0, current_hp / max_hp)

        def draw_hp_bar(event):
            hp_canvas.delete("all")
            hp_canvas.create_rectangle(
                0, 0, event.width * hp_ratio, 18, fill=MINT, outline=""
            )

        hp_canvas.bind("<Configure>", draw_hp_bar)

    def _build_daily_challenges(self):

        today = datetime.now().strftime("%Y-%m-%d")
        challenges = get_daily_challenges()

        today_completed = sum(
            1 for challenge in challenges
            if challenge[1] == today and challenge[6] == "Completed"
        )

        skip_used = get_challenge_skip_count()
        skip_remaining = max(0, 2 - skip_used)

        section_header = tk.Frame(self.content_area, bg=BG)
        section_header.pack(fill="x", padx=25, pady=(20, 10))

        tk.Label(
            section_header,
            text="DAILY CHALLENGES",
            font=("Consolas", 15, "bold"),
            fg=TEXT,
            bg=BG,
        ).pack(side="left")

        tk.Label(
            section_header,
            text=f"{today_completed} / 3 Completed",
            font=("Consolas", 10, "bold"),
            fg=MINT,
            bg=BG,
        ).pack(side="right")

        # DAILY RESET COUNTDOWN
        daily_timer_label = tk.Label(
            self.content_area,
            text="Daily Reset: Calculating...",
            font=("Consolas", 10, "bold"),
            fg=MINT,
            bg=BG,
        )
        daily_timer_label.pack(anchor="w", padx=25, pady=(0, 10))
        self.update_daily_countdown(daily_timer_label)

        tk.Label(
            self.content_area,
            text=f"Skip remaining: {skip_remaining} / 2",
            font=("Consolas", 10),
            fg=GOLD,
            bg=BG,
        ).pack(anchor="e", padx=25, pady=(0, 10))

        if not challenges:
            tk.Label(
                self.content_area,
                text="No challenges available.",
                font=("Consolas", 11),
                fg=TEXT_MUTED,
                bg=BG,
            ).pack(pady=20)
            return

        for challenge in challenges:
            (
                challenge_id,
                created_date,
                challenge_title,
                description,
                difficulty,
                attack_points,
                status,
                _completed_at,
            ) = challenge

            card = tk.Frame(
                self.content_area,
                bg=PANEL,
                highlightbackground=BORDER,
                highlightthickness=2,
            )
            card.pack(fill="x", padx=25, pady=6)

            content_frame = tk.Frame(card, bg=PANEL)
            content_frame.pack(fill="x", padx=15, pady=12)

            tk.Label(
                content_frame,
                text=challenge_title,
                font=("Consolas", 12, "bold"),
                fg=TEXT,
                bg=PANEL,
            ).pack(anchor="w")

            tk.Label(
                content_frame,
                text=description,
                font=("Consolas", 9),
                fg=TEXT_MUTED,
                bg=PANEL,
                wraplength=500,
                justify="left",
            ).pack(anchor="w", pady=4)

            info_frame = tk.Frame(content_frame, bg=PANEL)
            info_frame.pack(fill="x", pady=(5, 0))

            tk.Label(
                info_frame,
                text=f"{difficulty}  |  +{attack_points} ATK",
                font=("Consolas", 9, "bold"),
                fg=GOLD,
                bg=PANEL,
            ).pack(side="left")

            if status == "Completed":
                tk.Label(
                    info_frame,
                    text="COMPLETED ✓",
                    font=("Consolas", 9, "bold"),
                    fg=MINT,
                    bg=PANEL,
                ).pack(side="right")
                continue

            tk.Label(
                info_frame,
                text=f"{created_date}  |  PENDING",
                font=("Consolas", 8),
                fg=TEXT_MUTED,
                bg=PANEL,
            ).pack(side="right")

            button_frame = tk.Frame(content_frame, bg=PANEL)
            button_frame.pack(anchor="e", pady=(10, 0))

            tk.Button(
                button_frame,
                text="Complete",
                font=("Consolas", 9, "bold"),
                fg="white",
                bg=PURPLE,
                activebackground=PURPLE_DARK,
                activeforeground="white",
                relief="flat",
                padx=15,
                pady=6,
                cursor="hand2",
                command=lambda cid=challenge_id: self.complete_challenge(cid),
            ).pack(side="left", padx=4)

            tk.Button(
                button_frame,
                text="Skip",
                font=("Consolas", 9, "bold"),
                fg=TEXT,
                bg=PANEL_LIGHT,
                activebackground=BORDER,
                activeforeground=TEXT,
                relief="flat",
                padx=15,
                pady=6,
                cursor="hand2",
                state="normal" if skip_remaining > 0 else "disabled",
                command=lambda cid=challenge_id: self.skip_challenge(cid),
            ).pack(side="left", padx=4)

    def show_monster_preview(self, monster_data):

        (
            monster_id,
            stage,
            monster_name,
            max_hp,
            current_hp,
            defeated,
        ) = monster_data

        current_monster = get_current_monster()

        if defeated:
            status, status_color = "DEFEATED", MINT
        elif current_monster and monster_id == current_monster[0]:
            status, status_color = "CURRENT MONSTER", PURPLE
        else:
            status, status_color = "UPCOMING MONSTER", GOLD

        reward_name, reward_description = MONSTER_PREVIEW_REWARDS[stage]

        preview_window = tk.Toplevel(self.root)
        preview_window.title("Monster Preview")
        preview_window.geometry("420x480")
        preview_window.configure(bg=BG)
        preview_window.resizable(False, False)

        tk.Label(
            preview_window,
            text=f"MONSTER {stage} / 3",
            font=("Consolas", 12, "bold"),
            fg=GOLD,
            bg=BG,
        ).pack(pady=(20, 5))

        # MONSTER PNG IMAGE
        try:

            monster_image = self.load_monster_image(
                stage,
                size=(180, 180)
            )

            monster_image_label = tk.Label(
                preview_window,
                image=monster_image,
                bg=BG
            )

            # Keep image reference to prevent disappearing
            monster_image_label.image = monster_image

            monster_image_label.pack(pady=10)

        except (FileNotFoundError, OSError) as error:

            print(f"Monster image error: {error}")

            tk.Label(
                preview_window,
                text="Monster Image Not Found",
                font=("Consolas", 11),
                fg=PINK,
                bg=BG
            ).pack(pady=10)

        tk.Label(
            preview_window,
            text=monster_name,
            font=("Consolas", 20, "bold"),
            fg=TEXT,
            bg=BG,
        ).pack(pady=5)

        tk.Label(
            preview_window,
            text=status,
            font=("Consolas", 10, "bold"),
            fg=status_color,
            bg=BG,
        ).pack(pady=5)

        tk.Label(
            preview_window,
            text=f"HP: {current_hp} / {max_hp}",
            font=("Consolas", 11, "bold"),
            fg=MINT,
            bg=BG,
        ).pack(pady=10)

        reward_frame = tk.Frame(
            preview_window,
            bg=PANEL,
            highlightbackground=BORDER,
            highlightthickness=2,
        )
        reward_frame.pack(fill="x", padx=25, pady=15)

        tk.Label(
            reward_frame,
            text="DEFEAT REWARD",
            font=("Consolas", 11, "bold"),
            fg=GOLD,
            bg=PANEL,
        ).pack(pady=(15, 5))

        tk.Label(
            reward_frame,
            text=reward_name,
            font=("Consolas", 14, "bold"),
            fg=TEXT,
            bg=PANEL,
        ).pack(pady=5)

        tk.Label(
            reward_frame,
            text=reward_description,
            font=("Consolas", 9),
            fg=TEXT_MUTED,
            bg=PANEL,
            wraplength=320,
            justify="center",
        ).pack(padx=15, pady=(5, 15))

        tk.Button(
            preview_window,
            text="CLOSE",
            font=("Consolas", 10, "bold"),
            fg=TEXT,
            bg=PURPLE,
            activebackground=PURPLE_DARK,
            relief="flat",
            cursor="hand2",
            padx=25,
            pady=8,
            command=preview_window.destroy,
        ).pack(pady=10)

    def complete_challenge(self, challenge_id):
        complete_daily_challenge(challenge_id)
        self.show_page("Challenge")

    def skip_challenge(self, challenge_id):
        skip_daily_challenge(challenge_id)
        self.show_page("Challenge")

    def update_daily_countdown(self, label):

        if not label.winfo_exists():
            return

        now = datetime.now()

        next_day = (now + timedelta(days=1)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )

        remaining = int((next_day - now).total_seconds())

        hours, remainder = divmod(remaining, 3600)
        minutes, seconds = divmod(remainder, 60)

        label.config(
            text=f"Daily Reset: {hours:02d}h {minutes:02d}m {seconds:02d}s"
        )

        label.after(1000, lambda: self.update_daily_countdown(label))

    def update_weekly_countdown(self, label):

        if not label.winfo_exists():
            return

        now = datetime.now()

        days_until_monday = (7 - now.weekday()) % 7 or 7

        next_monday = (now + timedelta(days=days_until_monday)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )

        remaining = int((next_monday - now).total_seconds())

        days, remainder = divmod(remaining, 86400)
        hours, remainder = divmod(remainder, 3600)
        minutes, seconds = divmod(remainder, 60)

        label.config(
            text=(
                f"Weekly Reset: {days}d "
                f"{hours:02d}h {minutes:02d}m {seconds:02d}s"
            )
        )

        label.after(1000, lambda: self.update_weekly_countdown(label))

    # ==================================
    # CALENDAR PAGE
    # ==================================

    def create_calendar_page(self):

        main_frame = tk.Frame(self.content_area, bg=LIGHT_BG)
        main_frame.pack(fill="both", expand=True, padx=25, pady=20)

        tk.Label(
            main_frame,
            text="Study Calendar",
            font=("Consolas", 25, "bold"),
            fg=TEXT,
            bg=LIGHT_BG,
        ).pack(anchor="w")

        tk.Label(
            main_frame,
            text="Keep track of your deadlines and plan your study schedule.",
            font=("Consolas", 10),
            fg=TEXT_MUTED,
            bg=LIGHT_BG,
        ).pack(anchor="w", pady=(5, 20))

        content_frame = tk.Frame(main_frame, bg=LIGHT_BG)
        content_frame.pack(fill="both", expand=True)

        # Left side: Calendar
        calendar_frame = tk.Frame(
            content_frame,
            bg=PANEL,
            highlightbackground=BORDER,
            highlightthickness=2,
        )
        calendar_frame.pack(side="left", fill="both", expand=True, padx=(0, 12))

        tk.Label(
            calendar_frame,
            text="Monthly Overview",
            font=("Consolas", 15, "bold"),
            fg=TEXT,
            bg=PANEL,
        ).pack(anchor="w", padx=20, pady=(20, 10))

        self.calendar_widget = Calendar(
            calendar_frame,
            selectmode="day",
            date_pattern="yyyy-mm-dd",
            background=SIDEBAR,
            foreground=TEXT,
            headersbackground=PANEL,
            headersforeground=GOLD,
            selectbackground=PURPLE,
            selectforeground=TEXT,
            normalbackground=PANEL,
            normalforeground=TEXT,
            weekendbackground=PANEL_LIGHT,
            weekendforeground=GOLD,
            othermonthbackground=BG,
            othermonthforeground=TEXT_MUTED,
            bordercolor=BORDER,
            font=("Consolas", 11),
            headersfont=("Consolas", 10, "bold"),
        )
        self.calendar_widget.pack(padx=15, pady=15, fill="both", expand=True)

        self.calendar_widget.tag_config(
            "deadline", background=PURPLE, foreground=TEXT
        )

        self.calendar_widget.bind(
            "<<CalendarSelected>>",
            lambda event: self.update_calendar_tasks(),
        )

        # Right side: daily task list
        task_frame = tk.Frame(
            content_frame,
            bg=PANEL,
            highlightbackground=BORDER,
            highlightthickness=2,
        )
        task_frame.pack(side="right", fill="both", expand=True)

        tk.Label(
            task_frame,
            text="Daily Tasks",
            font=("Consolas", 15, "bold"),
            fg=TEXT,
            bg=PANEL,
        ).pack(anchor="w", padx=20, pady=(20, 5))

        self.calendar_date_label = tk.Label(
            task_frame, text="", font=("Consolas", 10), fg=PURPLE, bg=PANEL
        )
        self.calendar_date_label.pack(anchor="w", padx=20, pady=(0, 15))

        table_frame = tk.Frame(task_frame, bg=PANEL)
        table_frame.pack(fill="both", expand=True, padx=15, pady=(0, 15))

        columns = ("Name", "Subject", "Priority", "Status")

        self.calendar_task_tree = ttk.Treeview(
            table_frame, columns=columns, show="headings", height=12
        )

        headings = {
            "Name": ("Task", 150, "w"),
            "Subject": ("Subject", 90, "center"),
            "Priority": ("Priority", 75, "center"),
            "Status": ("Status", 80, "center"),
        }

        for column, (text, width, anchor) in headings.items():
            self.calendar_task_tree.heading(column, text=text)
            self.calendar_task_tree.column(column, width=width, anchor=anchor)

        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.calendar_task_tree.yview,
        )
        self.calendar_task_tree.configure(yscrollcommand=scrollbar.set)

        self.calendar_task_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.load_calendar_events()
        self.update_calendar_tasks()

    def load_calendar_events(self):

        for task in get_tasks():
            task_name = task[1]
            deadline = task[3]

            try:
                deadline_date = datetime.strptime(deadline, "%Y-%m-%d").date()
                self.calendar_widget.calevent_create(
                    deadline_date, task_name, tags=("deadline",)
                )
            except (ValueError, TypeError):
                continue

    def update_calendar_tasks(self):

        selected_date = self.calendar_widget.get_date()

        self.calendar_date_label.config(text=f"Tasks for {selected_date}")

        for item in self.calendar_task_tree.get_children():
            self.calendar_task_tree.delete(item)

        found_tasks = 0

        for task in get_tasks():
            task_id, task_name, subject, deadline, priority, status = task[:6]

            if deadline == selected_date:
                self.calendar_task_tree.insert(
                    "",
                    "end",
                    iid=str(task_id),
                    values=(task_name, subject, priority, status),
                )
                found_tasks += 1

        if found_tasks == 0:
            self.calendar_task_tree.insert(
                "", "end", values=("No tasks", "-", "-", "-")
            )

    # ==================================
    # ANALYTICS PAGE
    # ==================================

    def create_analytics_page(self):

        stats = get_dashboard_stats()
        subject_stats = get_subject_stats()

        total = stats["total"]
        completed = stats["completed"]
        pending = stats["pending"]
        overdue = stats["overdue"]
        completion_rate = stats["completion_rate"]

        main_frame = tk.Frame(self.content_area, bg=BG)
        main_frame.pack(fill="both", expand=True, padx=25, pady=20)

        tk.Label(
            main_frame,
            text="ANALYTICS & INSIGHTS",
            font=("Consolas", 24, "bold"),
            fg=GOLD,
            bg=BG,
        ).pack(anchor="w")

        tk.Label(
            main_frame,
            text="Track your progress and analyze your productivity.",
            font=("Consolas", 10),
            fg=TEXT_MUTED,
            bg=BG,
        ).pack(anchor="w", pady=(5, 20))

        # STATISTICS CARDS
        cards_frame = tk.Frame(main_frame, bg=BG)
        cards_frame.pack(fill="x", pady=(0, 20))

        card_data = [
            ("TOTAL MISSIONS", total, PURPLE),
            ("COMPLETED", completed, MINT),
            ("PENDING", pending, BLUE),
            ("OVERDUE", overdue, PINK),
        ]

        for index, (title, value, color) in enumerate(card_data):
            card = tk.Frame(
                cards_frame,
                bg=PANEL,
                highlightbackground=BORDER,
                highlightthickness=2,
            )
            card.grid(row=0, column=index, padx=6, sticky="nsew")

            tk.Label(
                card,
                text=title,
                font=("Consolas", 9, "bold"),
                fg=TEXT_MUTED,
                bg=PANEL,
            ).pack(anchor="w", padx=15, pady=(15, 5))

            tk.Label(
                card,
                text=str(value),
                font=("Consolas", 25, "bold"),
                fg=color,
                bg=PANEL,
            ).pack(anchor="w", padx=15, pady=(0, 15))

            cards_frame.grid_columnconfigure(index, weight=1)

        # CHARTS CONTAINER
        charts_frame = tk.Frame(main_frame, bg=BG)
        charts_frame.pack(fill="both", expand=True, pady=(0, 20))

        self._build_completion_chart(
            charts_frame, total, completed, completion_rate
        )
        self._build_subject_chart(charts_frame, subject_stats)

        # PRODUCTIVITY INSIGHTS
        insights_frame = tk.Frame(
            main_frame,
            bg=PANEL,
            highlightbackground=BORDER,
            highlightthickness=2,
        )
        insights_frame.pack(fill="x", pady=(0, 10))

        tk.Label(
            insights_frame,
            text="PRODUCTIVITY INSIGHTS",
            font=("Consolas", 13, "bold"),
            fg=GOLD,
            bg=PANEL,
        ).pack(anchor="w", padx=20, pady=(15, 10))

        if total == 0:
            insight = (
                "Your adventure has not started yet!\n"
                "Create your first mission to begin your journey."
            )
        elif completion_rate >= 80:
            insight = (
                "Excellent work, adventurer!\n"
                "Your completion rate is very high. "
                "Keep maintaining your consistency!"
            )
        elif completion_rate >= 50:
            insight = (
                "Good progress!\n"
                "You have completed more than half of your missions. "
                "Keep going!"
            )
        elif completed > 0:
            insight = (
                "You are making progress!\n"
                "Try completing your pending missions one by one."
            )
        else:
            insight = (
                "Your journey is just beginning!\n"
                "Complete your first mission to build momentum."
            )

        if overdue > 0:
            insight += (
                f"\n\nWARNING: You currently have {overdue} "
                "overdue mission(s). Consider prioritizing them."
            )

        if subject_stats:
            top_subject = max(subject_stats, key=subject_stats.get)
            insight += (
                f"\n\nMost Active Subject: {top_subject} "
                f"({subject_stats[top_subject]} missions)"
            )

        tk.Label(
            insights_frame,
            text=insight,
            font=("Consolas", 10),
            fg=TEXT,
            bg=PANEL,
            justify="left",
            wraplength=850,
        ).pack(anchor="w", padx=20, pady=(0, 18))

    def _build_completion_chart(self, parent, total, completed, completion_rate):

        frame = tk.Frame(
            parent,
            bg=PANEL,
            highlightbackground=BORDER,
            highlightthickness=2,
        )
        frame.pack(side="left", fill="both", expand=True, padx=(0, 8))

        tk.Label(
            frame,
            text="COMPLETION RATE",
            font=("Consolas", 12, "bold"),
            fg=GOLD,
            bg=PANEL,
        ).pack(anchor="w", padx=15, pady=(15, 0))

        fig = plt.Figure(figsize=(4, 3), dpi=100, facecolor=PANEL)
        ax = fig.add_subplot(111)
        ax.set_facecolor(PANEL)

        if total > 0:
            remaining = max(total - completed, 0)

            ax.pie(
                [completed, remaining],
                colors=[MINT, PANEL_LIGHT],
                startangle=90,
                autopct="%1.1f%%",
                pctdistance=0.78,
                wedgeprops={"width": 0.35, "edgecolor": PANEL},
                textprops={"color": TEXT, "fontsize": 9},
            )
            center_text = f"{completion_rate}%"

        else:
            ax.pie(
                [1],
                colors=[PANEL_LIGHT],
                startangle=90,
                wedgeprops={"width": 0.35, "edgecolor": PANEL},
            )
            center_text = "0%"

        ax.text(
            0, 0, center_text,
            ha="center", va="center",
            fontsize=20, fontweight="bold", color=GOLD,
        )
        ax.set_aspect("equal")
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=5)

    def _build_subject_chart(self, parent, subject_stats):

        frame = tk.Frame(
            parent,
            bg=PANEL,
            highlightbackground=BORDER,
            highlightthickness=2,
        )
        frame.pack(side="right", fill="both", expand=True, padx=(8, 0))

        tk.Label(
            frame,
            text="TASKS BY SUBJECT",
            font=("Consolas", 12, "bold"),
            fg=GOLD,
            bg=PANEL,
        ).pack(anchor="w", padx=15, pady=(15, 0))

        fig = plt.Figure(figsize=(4, 3), dpi=100, facecolor=PANEL)
        ax = fig.add_subplot(111)
        ax.set_facecolor(PANEL)

        main_subjects = [
            "Math", "Physics", "Biology", "Chemistry", "History", "P.E."
        ]

        chart_stats = {subject: 0 for subject in main_subjects}
        others_count = 0

        for subject, count in subject_stats.items():
            if subject in chart_stats:
                chart_stats[subject] += count
            else:
                others_count += count

        chart_stats["Others"] = others_count

        subjects = list(chart_stats.keys())
        task_counts = list(chart_stats.values())

        bars = ax.bar(
            subjects,
            task_counts,
            color=PURPLE,
            width=0.6,
            edgecolor=GOLD,
            linewidth=0.5,
        )

        ax.set_ylabel("Number of Tasks", color=TEXT_MUTED, fontsize=9)
        ax.set_title(
            "Task Distribution by Subject", fontsize=10, color=GOLD, pad=12
        )
        ax.set_ylim(0, max(task_counts + [1]) + 1)

        ax.tick_params(
            axis="x", colors=TEXT_MUTED, labelrotation=25, labelsize=8
        )
        ax.tick_params(axis="y", colors=TEXT_MUTED, labelsize=8)

        ax.bar_label(bars, padding=3, color=GOLD, fontsize=9)

        for spine in ax.spines.values():
            spine.set_color(BORDER)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        ax.grid(
            axis="y", color=BORDER, linestyle="--", linewidth=0.5, alpha=0.5
        )
        ax.set_axisbelow(True)

        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=5)

    # ==================================
    # HISTORY PAGE
    # ==================================

    def create_history_page(self):

        history_frame = tk.Frame(self.content_area, bg=LIGHT_BG)
        history_frame.pack(fill="both", expand=True, padx=25, pady=25)

        tk.Label(
            history_frame,
            text="Task History",
            font=("Consolas", 24, "bold"),
            fg=TEXT,
            bg=LIGHT_BG,
        ).pack(anchor="w", pady=(0, 5))

        tk.Label(
            history_frame,
            text="Review your completed and deleted tasks.",
            font=("Consolas", 11),
            fg=TEXT_MUTED,
            bg=LIGHT_BG,
        ).pack(anchor="w", pady=(0, 20))

        # Search and filter section
        filter_frame = tk.Frame(history_frame, bg=LIGHT_BG)
        filter_frame.pack(fill="x", pady=(0, 15))

        tk.Label(
            filter_frame,
            text="Search:",
            font=("Consolas", 10, "bold"),
            bg=LIGHT_BG,
            fg=TEXT,
        ).pack(side="left", padx=(0, 8))

        self.history_search_var = tk.StringVar()

        search_entry = ttk.Entry(
            filter_frame, textvariable=self.history_search_var, width=30
        )
        search_entry.pack(side="left", padx=(0, 20))
        search_entry.bind(
            "<KeyRelease>", lambda event: self.update_history_table()
        )

        tk.Label(
            filter_frame,
            text="Status:",
            font=("Consolas", 10, "bold"),
            bg=LIGHT_BG,
            fg=TEXT,
        ).pack(side="left", padx=(0, 8))

        self.history_filter_var = tk.StringVar(value="All")

        filter_box = ttk.Combobox(
            filter_frame,
            textvariable=self.history_filter_var,
            values=["All", "Completed", "Deleted"],
            state="readonly",
            width=15,
        )
        filter_box.pack(side="left")
        filter_box.bind(
            "<<ComboboxSelected>>", lambda event: self.update_history_table()
        )

        # Table
        table_frame = tk.Frame(history_frame, bg=PANEL)
        table_frame.pack(fill="both", expand=True)

        columns = ("name", "subject", "deadline", "priority",
                   "action", "xp", "date")

        self.history_tree = ttk.Treeview(
            table_frame, columns=columns, show="headings"
        )

        column_config = {
            "name": ("Task Name", 180, "w"),
            "subject": ("Subject", 110, "w"),
            "deadline": ("Deadline", 110, "w"),
            "priority": ("Priority", 90, "w"),
            "action": ("Result", 100, "w"),
            "xp": ("XP Earned", 90, "center"),
            "date": ("Action Date", 160, "w"),
        }

        for column, (text, width, anchor) in column_config.items():
            self.history_tree.heading(column, text=text)
            self.history_tree.column(column, width=width, anchor=anchor)

        scrollbar = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.history_tree.yview
        )
        self.history_tree.configure(yscrollcommand=scrollbar.set)

        self.history_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.history_tree.tag_configure("completed", foreground="#269B68")
        self.history_tree.tag_configure("deleted", foreground="#D9534F")

        self.update_history_table()

    def update_history_table(self):

        for item in self.history_tree.get_children():
            self.history_tree.delete(item)

        search_text = self.history_search_var.get().strip().lower()
        selected_filter = self.history_filter_var.get()

        for item in get_task_history():

            # Database column indexes:
            # 0 = history_id, 1 = original_task_id, 2 = name, 3 = subject,
            # 4 = deadline, 5 = priority, 6 = original_status,
            # 7 = action, 8 = action_date, 9 = xp_earned
            task_name = item[2]
            subject = item[3]
            deadline = item[4]
            priority = item[5]
            action = str(item[7]).capitalize()
            action_date = item[8]
            xp_earned = item[9]

            if selected_filter != "All" and action != selected_filter:
                continue

            if search_text not in f"{task_name} {subject}".lower():
                continue

            self.history_tree.insert(
                "",
                "end",
                values=(
                    task_name,
                    subject,
                    deadline,
                    priority,
                    action,
                    f"+{xp_earned} XP" if xp_earned > 0 else "0 XP",
                    action_date,
                ),
                tags=("completed" if action == "Completed" else "deleted",),
            )
            
    def set_page_background(self, page_name):

        image_path = os.path.join(
            UI_ASSET_DIR,
            "backgrounds",
            f"{page_name.lower()}.png"
        )

        self.page_bg_original = Image.open(image_path).convert("RGBA")

        self.page_bg_label = tk.Label(
            self.content_area,
            bd=0,
            highlightthickness=0
        )

        self.page_bg_label.place(
            x=0,
            y=0,
            relwidth=1,
            relheight=1
        )

        self.page_bg_label.lower()

        # Resize background ketika ukuran halaman berubah
        self.content_area.bind(
            "<Configure>",
            self.resize_page_background,
            add="+"
        )

        self.resize_page_background()

    def resize_page_background(self, event=None):

        if not hasattr(self, "page_bg_original"):
            return

        width = self.content_area.winfo_width()
        height = self.content_area.winfo_height()

        if width <= 1 or height <= 1:
            return

        image = self.page_bg_original.resize(
            (width, height),
            Image.Resampling.LANCZOS
        )

        photo = ImageTk.PhotoImage(image)

        self.page_bg_label.configure(image=photo)

        # Keep image reference alive
        self.page_bg_label.image = photo

        self.page_bg_label.lower()