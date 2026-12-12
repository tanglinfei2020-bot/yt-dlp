"""浅色/深色两套 ttk 主题，配色参考 Mister Download Manager 的 Classic 与 Dark 外观。"""

from __future__ import annotations

from tkinter import ttk


PALETTES = {
    "light": {
        "bg": "#f5f6f8",
        "surface": "#ffffff",
        "sidebar": "#eceef1",
        "text": "#1f2329",
        "muted": "#6b7280",
        "accent": "#2563eb",
        "accent_text": "#ffffff",
        "success": "#16a34a",
        "warning": "#d97706",
        "danger": "#dc2626",
        "row_alt": "#f9fafb",
        "border": "#d8dce3",
    },
    "dark": {
        "bg": "#1e2024",
        "surface": "#26292f",
        "sidebar": "#23262b",
        "text": "#e5e7eb",
        "muted": "#9ca3af",
        "accent": "#3b82f6",
        "accent_text": "#ffffff",
        "success": "#22c55e",
        "warning": "#f59e0b",
        "danger": "#ef4444",
        "row_alt": "#2c3036",
        "border": "#3a3f47",
    },
}


def apply_theme(root: ttk.Frame, theme_name: str) -> dict:
    """在根窗口上应用主题并返回当前调色板。"""
    colors = PALETTES[theme_name if theme_name in PALETTES else "light"]
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    root.configure(bg=colors["bg"])
    style.configure(".", background=colors["bg"], foreground=colors["text"],
                    bordercolor=colors["border"], focuscolor=colors["accent"],
                    lightcolor=colors["surface"], darkcolor=colors["border"],
                    fieldbackground=colors["surface"], troughcolor=colors["sidebar"])
    style.configure("TFrame", background=colors["bg"])
    style.configure("Surface.TFrame", background=colors["surface"])
    style.configure("Sidebar.TFrame", background=colors["sidebar"])
    style.configure("TLabel", background=colors["bg"], foreground=colors["text"])
    style.configure("Surface.TLabel", background=colors["surface"], foreground=colors["text"])
    style.configure("Sidebar.TLabel", background=colors["sidebar"], foreground=colors["text"])
    style.configure("Muted.TLabel", background=colors["bg"], foreground=colors["muted"])
    style.configure("SidebarMuted.TLabel", background=colors["sidebar"],
                    foreground=colors["muted"])
    style.configure("Header.TLabel", background=colors["sidebar"],
                    foreground=colors["text"], font=("Segoe UI", 13, "bold"))
    style.configure("Title.TLabel", background=colors["bg"],
                    foreground=colors["text"], font=("Segoe UI", 16, "bold"))
    style.configure("Accent.TButton", background=colors["accent"],
                    foreground=colors["accent_text"], font=("Segoe UI", 10, "bold"),
                    borderwidth=0, padding=(14, 7))
    style.map("Accent.TButton",
              background=[("active", colors["warning"]), ("disabled", colors["border"])])
    style.configure("TButton", padding=(10, 5), borderwidth=1)
    style.map("TButton",
              background=[("active", colors["sidebar"])],
              foreground=[("disabled", colors["muted"])])
    style.configure("Treeview", background=colors["surface"],
                    fieldbackground=colors["surface"], foreground=colors["text"],
                    rowheight=30, borderwidth=0)
    style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                    background=colors["sidebar"], foreground=colors["text"],
                    relief="flat", padding=(6, 7))
    style.map("Treeview", background=[("selected", colors["accent"])],
              foreground=[("selected", colors["accent_text"])])
    style.configure("TEntry", insertcolor=colors["text"], padding=4)
    style.configure("TCombobox", padding=4)
    style.configure("TProgressbar", background=colors["accent"],
                    troughcolor=colors["sidebar"], borderwidth=0, thickness=12)
    style.configure("TNotebook", background=colors["bg"], borderwidth=0)
    style.configure("TNotebook.Tab", padding=(14, 7), background=colors["sidebar"])
    style.map("TNotebook.Tab", background=[("selected", colors["accent"])],
              foreground=[("selected", colors["accent_text"])])
    style.configure("Category.TButton", background=colors["sidebar"],
                    foreground=colors["text"], borderwidth=0, padding=(8, 7),
                    anchor="w", font=("Segoe UI", 10))
    style.map("Category.TButton",
              background=[("active", colors["border"]), ("selected", colors["accent"])],
              foreground=[("selected", colors["accent_text"])])
    return colors
