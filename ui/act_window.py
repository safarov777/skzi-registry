"""Окно выдачи СКЗИ и работы с актами выдачи (требования R6, R7)."""

from __future__ import annotations

from datetime import date, datetime
import re
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable

import db
from ui.login_window import center_window

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class IssueSkziDialog(tk.Toplevel):
    """Диалог выдачи СКЗИ пользователю со сменой статуса на «Выдано»."""

    def __init__(
        self,
        master: tk.Misc,
        skzi_record: dict[str, Any],
        current_user: dict[str, Any],
        on_issued: Callable[[dict[str, Any]], None],
    ) -> None:
        super().__init__(master)
        self._skzi = skzi_record
        self._current_user = current_user
        self._on_issued = on_issued
        self._users: list[dict[str, Any]] = []

        self.title("Выдача СКЗИ")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()

        self._user_var = tk.StringVar()
        self._date_var = tk.StringVar(value=date.today().isoformat())

        if not self._load_users():
            self.destroy()
            return

        self._build_ui()
        center_window(self, 470, 260)

        self.bind("<Return>", self._handle_enter)
        self.bind("<Escape>", self._handle_escape)

    def _load_users(self) -> bool:
        try:
            self._users = db.get_users()
        except db.DatabaseError as exc:
            messagebox.showerror("Ошибка загрузки пользователей", str(exc), parent=self)
            return False

        if not self._users:
            messagebox.showwarning(
                "Нет пользователей",
                "В справочнике нет пользователей. Сначала добавьте пользователя.",
                parent=self,
            )
            return False

        return True

    def _build_ui(self) -> None:
        container = ttk.Frame(self, padding=18)
        container.pack(fill=tk.BOTH, expand=True)
        container.columnconfigure(1, weight=1)

        info_text = (
            f"{self._skzi['type']} — {self._skzi['name']}\n"
            f"Серийный номер: {self._skzi['serial']}  |  Сертификат до: {self._skzi['cert_end']}"
        )
        ttk.Label(container, text="Выдаваемое СКЗИ:", font=("Segoe UI", 9, "bold")).grid(
            row=0,
            column=0,
            columnspan=2,
            sticky=tk.W,
            pady=(0, 4),
        )
        ttk.Label(container, text=info_text).grid(
            row=1,
            column=0,
            columnspan=2,
            sticky=tk.W,
            pady=(0, 14),
        )

        ttk.Label(container, text="Получатель:").grid(row=2, column=0, sticky=tk.W, pady=6, padx=(0, 10))
        labels = [f"{u['fio']} ({u['department']})" for u in self._users]
        self._user_combo = ttk.Combobox(
            container,
            textvariable=self._user_var,
            values=labels,
            state="readonly",
        )
        self._user_combo.grid(row=2, column=1, sticky=tk.EW, pady=6)
        self._user_combo.current(0)

        ttk.Label(container, text="Дата выдачи (ГГГГ-ММ-ДД):").grid(
            row=3,
            column=0,
            sticky=tk.W,
            pady=6,
            padx=(0, 10),
        )
        ttk.Entry(container, textvariable=self._date_var).grid(row=3, column=1, sticky=tk.EW, pady=6)

        btn_frame = ttk.Frame(container)
        btn_frame.grid(row=4, column=0, columnspan=2, sticky=tk.E, pady=(16, 0))

        ttk.Button(btn_frame, text="Отмена", command=self.destroy).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(btn_frame, text="Оформить выдачу", command=self._submit).pack(side=tk.LEFT)

    def _handle_enter(self, _event: tk.Event[tk.Misc]) -> None:
        self._submit()

    def _handle_escape(self, _event: tk.Event[tk.Misc]) -> None:
        self.destroy()

    def _submit(self) -> None:
        idx = self._user_combo.current()
        if idx < 0 or idx >= len(self._users):
            messagebox.showwarning("Проверка ввода", "Выберите пользователя.", parent=self)
            return

        issue_date = self._date_var.get().strip()
        if not _DATE_RE.match(issue_date):
            messagebox.showwarning(
                "Ошибка валидации",
                "Дата выдачи должна быть в формате ГГГГ-ММ-ДД.",
                parent=self,
            )
            return
        try:
            datetime.strptime(issue_date, "%Y-%m-%d")
        except ValueError:
            messagebox.showwarning(
                "Ошибка валидации",
                "Указана несуществующая календарная дата выдачи.",
                parent=self,
            )
            return

        selected_user = self._users[idx]
        try:
            act_data = db.issue_skzi(
                skzi_id=int(self._skzi["id"]),
                user_id=int(selected_user["id"]),
                issue_date=issue_date,
            )
        except db.DatabaseError as exc:
            messagebox.showerror("Ошибка выдачи СКЗИ", str(exc), parent=self)
            return

        act_data["issuer_fio"] = self._current_user["fio"]
        self.destroy()
        self._on_issued(act_data)
