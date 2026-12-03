"""Точка входа приложения «Учёт СКЗИ»."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any

import db
from ui.login_window import LoginWindow
from ui.main_window import MainWindow


def main() -> None:
    """Запускает графическое приложение «Учёт СКЗИ»."""
    root = tk.Tk()
    style = ttk.Style(root)
    if "vista" in style.theme_names():
        style.theme_use("vista")

    def handle_tk_error(_exc_type: type[BaseException], exc_val: BaseException, _tb: Any) -> None:
        messagebox.showerror(
            "Ошибка приложения",
            f"Произошла непредвиденная ошибка:\n{exc_val}",
            parent=root,
        )

    root.report_callback_exception = handle_tk_error  # type: ignore[method-assign]

    try:
        db.verify_database()
    except db.DatabaseError as exc:
        root.withdraw()
        messagebox.showerror("Ошибка базы данных", str(exc))
        root.destroy()
        return

    def on_login_success(user: dict[str, Any]) -> None:
        MainWindow(root, current_user=user)

    LoginWindow(root, on_success=on_login_success)
    root.mainloop()


if __name__ == "__main__":
    main()
