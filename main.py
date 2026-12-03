"""Точка входа приложения «Учёт СКЗИ»."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any

from ui.login_window import LoginWindow


def main() -> None:
    """Запускает графическое приложение «Учёт СКЗИ»."""
    root = tk.Tk()
    style = ttk.Style(root)
    if "vista" in style.theme_names():
        style.theme_use("vista")

    def on_login_success(user: dict[str, Any]) -> None:
        messagebox.showinfo(
            "Успешный вход",
            f"Добро пожаловать, {user['fio']}!",
            parent=root,
        )
        root.destroy()

    LoginWindow(root, on_success=on_login_success)
    root.mainloop()


if __name__ == "__main__":
    main()
