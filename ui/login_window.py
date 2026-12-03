"""Окно авторизации пользователя (требование R1)."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable

import db


def center_window(window: tk.Tk | tk.Toplevel, width: int, height: int) -> None:
    """Размещает окно по центру экрана."""
    window.update_idletasks()
    screen_w = window.winfo_screenwidth()
    screen_h = window.winfo_screenheight()
    pos_x = max(0, (screen_w - width) // 2)
    pos_y = max(0, (screen_h - height) // 2)
    window.geometry(f"{width}x{height}+{pos_x}+{pos_y}")


class LoginWindow(ttk.Frame):
    """Форма входа по логину и паролю из таблицы users."""

    def __init__(
        self,
        master: tk.Tk,
        on_success: Callable[[dict[str, Any]], None],
    ) -> None:
        super().__init__(master, padding=24)
        self._root = master
        self._on_success = on_success

        self._root.title("Авторизация — Учёт СКЗИ")
        self._root.resizable(False, False)
        center_window(self._root, 400, 260)

        self._login_var = tk.StringVar()
        self._password_var = tk.StringVar()

        self._build_ui()
        self.pack(fill=tk.BOTH, expand=True)

        self._root.bind("<Return>", self._handle_enter)
        self._login_entry.focus_set()

    def _build_ui(self) -> None:
        title = ttk.Label(
            self,
            text="Система учёта СКЗИ",
            font=("Segoe UI", 14, "bold"),
        )
        title.pack(pady=(0, 4))

        subtitle = ttk.Label(
            self,
            text="Введите логин и пароль для входа",
            font=("Segoe UI", 9),
        )
        subtitle.pack(pady=(0, 16))

        form = ttk.Frame(self)
        form.pack(fill=tk.X)
        form.columnconfigure(1, weight=1)

        ttk.Label(form, text="Логин:").grid(row=0, column=0, sticky=tk.W, pady=6, padx=(0, 10))
        self._login_entry = ttk.Entry(form, textvariable=self._login_var)
        self._login_entry.grid(row=0, column=1, sticky=tk.EW, pady=6)

        ttk.Label(form, text="Пароль:").grid(row=1, column=0, sticky=tk.W, pady=6, padx=(0, 10))
        self._password_entry = ttk.Entry(form, textvariable=self._password_var, show="*")
        self._password_entry.grid(row=1, column=1, sticky=tk.EW, pady=6)

        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill=tk.X, pady=(18, 0))

        ttk.Button(btn_frame, text="Войти", command=self._submit).pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text="Выход", command=self._root.destroy).pack(
            side=tk.RIGHT,
            padx=(0, 8),
        )

    def _handle_enter(self, _event: tk.Event[tk.Misc]) -> None:
        self._submit()

    def _submit(self) -> None:
        login = self._login_var.get().strip()
        password = self._password_var.get()

        if not login or not password:
            messagebox.showwarning(
                "Проверка ввода",
                "Введите логин и пароль.",
                parent=self._root,
            )
            return

        try:
            user = db.authenticate_user(login, password)
        except db.DatabaseError as exc:
            messagebox.showerror("Ошибка базы данных", str(exc), parent=self._root)
            return

        if user is None:
            messagebox.showerror(
                "Ошибка авторизации",
                "Неверный логин или пароль.",
                parent=self._root,
            )
            self._password_var.set("")
            self._password_entry.focus_set()
            return

        self._root.unbind("<Return>")
        self.destroy()
        self._on_success(user)
