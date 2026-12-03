"""Точка входа приложения «Учёт СКЗИ»."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from ui.login_window import LoginWindow
from ui.main_window import MainWindow


def main() -> None:
    """Запускает графическое приложение «Учёт СКЗИ»."""
    root = tk.Tk()
    style = ttk.Style(root)
    if "vista" in style.theme_names():
        style.theme_use("vista")

    def on_login_success(user: dict[str, Any]) -> None:
        MainWindow(root, current_user=user)

    LoginWindow(root, on_success=on_login_success)
    root.mainloop()


if __name__ == "__main__":
    main()
