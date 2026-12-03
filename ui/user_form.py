"""Справочник пользователей: просмотр, добавление и редактирование (требование R5)."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable

import db
from ui.login_window import center_window


class UsersWindow(tk.Toplevel):
    """Модальное окно справочника пользователей."""

    COLUMNS: tuple[tuple[str, str, int], ...] = (
        ("fio", "ФИО", 220),
        ("department", "Подразделение", 150),
        ("position", "Должность", 175),
        ("login", "Логин", 110),
    )

    def __init__(self, master: tk.Misc, on_changed: Callable[[], None]) -> None:
        super().__init__(master)
        self._on_changed = on_changed
        self._users_by_id: dict[int, dict[str, Any]] = {}
        self._editing_user_id: int | None = None

        self.title("Справочник пользователей")
        self.minsize(700, 480)
        self.transient(master)
        self.grab_set()

        self._fio_var = tk.StringVar()
        self._dept_var = tk.StringVar()
        self._pos_var = tk.StringVar()
        self._login_var = tk.StringVar()
        self._pass_var = tk.StringVar()
        self._mode_var = tk.StringVar(value="Режим: добавление нового пользователя")

        self._build_ui()
        center_window(self, 760, 520)

        self.bind("<Escape>", self._handle_escape)
        self._refresh_users()

    def _build_ui(self) -> None:
        container = ttk.Frame(self, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        table_frame = ttk.Frame(container)
        table_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        col_ids = [col[0] for col in self.COLUMNS]
        self._tree = ttk.Treeview(
            table_frame,
            columns=col_ids,
            show="headings",
            selectmode="browse",
        )
        for col_id, heading, width in self.COLUMNS:
            self._tree.heading(col_id, text=heading)
            self._tree.column(col_id, width=width, minwidth=80, anchor=tk.W)

        y_scroll = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=y_scroll.set)
        self._tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        self._tree.bind("<<TreeviewSelect>>", self._on_select)

        form_box = ttk.LabelFrame(container, text="Карточка пользователя", padding=10)
        form_box.pack(fill=tk.X)
        form_box.columnconfigure(1, weight=1)
        form_box.columnconfigure(3, weight=1)

        ttk.Label(form_box, textvariable=self._mode_var, font=("Segoe UI", 9, "italic")).grid(
            row=0,
            column=0,
            columnspan=4,
            sticky=tk.W,
            pady=(0, 8),
        )

        ttk.Label(form_box, text="ФИО:").grid(row=1, column=0, sticky=tk.W, pady=4, padx=(0, 8))
        ttk.Entry(form_box, textvariable=self._fio_var).grid(
            row=1,
            column=1,
            sticky=tk.EW,
            pady=4,
            padx=(0, 14),
        )

        ttk.Label(form_box, text="Подразделение:").grid(
            row=1,
            column=2,
            sticky=tk.W,
            pady=4,
            padx=(0, 8),
        )
        ttk.Entry(form_box, textvariable=self._dept_var).grid(row=1, column=3, sticky=tk.EW, pady=4)

        ttk.Label(form_box, text="Должность:").grid(
            row=2,
            column=0,
            sticky=tk.W,
            pady=4,
            padx=(0, 8),
        )
        ttk.Entry(form_box, textvariable=self._pos_var).grid(
            row=2,
            column=1,
            sticky=tk.EW,
            pady=4,
            padx=(0, 14),
        )

        ttk.Label(form_box, text="Логин:").grid(row=2, column=2, sticky=tk.W, pady=4, padx=(0, 8))
        ttk.Entry(form_box, textvariable=self._login_var).grid(row=2, column=3, sticky=tk.EW, pady=4)

        ttk.Label(form_box, text="Пароль:").grid(row=3, column=0, sticky=tk.W, pady=4, padx=(0, 8))
        ttk.Entry(form_box, textvariable=self._pass_var, show="*").grid(
            row=3,
            column=1,
            sticky=tk.EW,
            pady=4,
            padx=(0, 14),
        )
        ttk.Label(
            form_box,
            text="(при редактировании можно оставить пустым)",
            font=("Segoe UI", 8),
        ).grid(row=3, column=2, columnspan=2, sticky=tk.W, pady=4)

        btn_frame = ttk.Frame(container)
        btn_frame.pack(fill=tk.X, pady=(10, 0))

        ttk.Button(btn_frame, text="Новый пользователь", command=self._reset_form).pack(
            side=tk.LEFT,
            padx=(0, 8),
        )
        ttk.Button(btn_frame, text="Сохранить", command=self._save).pack(side=tk.LEFT)
        ttk.Button(btn_frame, text="Закрыть", command=self.destroy).pack(side=tk.RIGHT)

    def _handle_escape(self, _event: tk.Event[tk.Misc]) -> None:
        self.destroy()

    def _refresh_users(self) -> None:
        try:
            users = db.get_users()
        except db.DatabaseError as exc:
            messagebox.showerror("Ошибка загрузки", str(exc), parent=self)
            return

        self._tree.delete(*self._tree.get_children())
        self._users_by_id.clear()
        for user in users:
            uid = int(user["id"])
            self._users_by_id[uid] = user
            self._tree.insert(
                "",
                tk.END,
                iid=str(uid),
                values=(user["fio"], user["department"], user["position"], user["login"]),
            )

    def _on_select(self, _event: tk.Event[tk.Misc]) -> None:
        selected = self._tree.selection()
        if not selected:
            return
        user = self._users_by_id.get(int(selected[0]))
        if user is None:
            return

        self._editing_user_id = int(user["id"])
        self._fio_var.set(user["fio"])
        self._dept_var.set(user["department"])
        self._pos_var.set(user["position"])
        self._login_var.set(user["login"])
        self._pass_var.set("")
        self._mode_var.set(f"Режим: редактирование пользователя «{user['fio']}»")

    def _reset_form(self) -> None:
        self._tree.selection_remove(self._tree.selection())
        self._editing_user_id = None
        self._fio_var.set("")
        self._dept_var.set("")
        self._pos_var.set("")
        self._login_var.set("")
        self._pass_var.set("")
        self._mode_var.set("Режим: добавление нового пользователя")

    def _save(self) -> None:
        fio = self._fio_var.get().strip()
        department = self._dept_var.get().strip()
        position = self._pos_var.get().strip()
        login = self._login_var.get().strip()
        password = self._pass_var.get()

        if not fio or not department or not position or not login:
            messagebox.showwarning(
                "Ошибка валидации",
                "Заполните поля: ФИО, подразделение, должность и логин.",
                parent=self,
            )
            return

        if self._editing_user_id is None and not password.strip():
            messagebox.showwarning(
                "Ошибка валидации",
                "Укажите пароль для нового пользователя.",
                parent=self,
            )
            return

        try:
            if self._editing_user_id is None:
                db.add_user(fio, department, position, login, password)
            else:
                db.update_user(self._editing_user_id, fio, department, position, login, password)
        except db.DatabaseError as exc:
            messagebox.showerror("Ошибка сохранения", str(exc), parent=self)
            return

        self._refresh_users()
        self._reset_form()
        self._on_changed()
