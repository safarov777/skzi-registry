"""Окно выдачи СКЗИ, формирования текстовых актов и просмотра журнала актов (R6, R7)."""

from __future__ import annotations

from datetime import date, datetime
import os
import re
import subprocess
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable

import db
from ui.login_window import center_window

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ACTS_DIR = os.path.join(db.BASE_DIR, "acts")


def format_act_text(act_data: dict[str, Any]) -> str:
    """Формирует текст акта приёма-передачи (выдачи) СКЗИ по шаблону (R7)."""
    issuer = act_data.get("issuer_fio") or "Администратор учёта СКЗИ"
    lines = [
        "=" * 64,
        f"                  АКТ ВЫДАЧИ СКЗИ № {act_data['act_number']}",
        "=" * 64,
        "",
        f"Дата составления : {act_data['act_date']}",
        f"Организация      : {act_data['organization']}",
        "",
        "--- Сведения о получателе ---",
        f"ФИО              : {act_data['user_fio']}",
        f"Подразделение    : {act_data['user_department']}",
        f"Должность        : {act_data['user_position']}",
        "",
        "--- Сведения о выдаваемом СКЗИ ---",
        f"Тип СКЗИ         : {act_data['skzi_type']}",
        f"Наименование     : {act_data['skzi_name']}",
        f"Серийный номер   : {act_data['skzi_serial']}",
        f"Сертификат до    : {act_data['skzi_cert_end']}",
        "",
        "Настоящим актом подтверждается передача указанного средства",
        "криптографической защиты информации пользователю для исполнения",
        "должностных обязанностей. Получатель ознакомлен с правилами",
        "хранения и использования СКЗИ.",
        "",
        f"Выдал   : _____________________  / {issuer} /",
        "",
        f"Получил : _____________________  / {act_data['user_fio']} /",
        "",
        f"Дата получения: «____» _______________ {str(act_data['act_date'])[:4]} г.",
        "=" * 64,
        "",
    ]
    return "\n".join(lines)


def save_act_file(
    act_data: dict[str, Any],
    acts_dir: str = ACTS_DIR,
) -> tuple[str, str]:
    """Сохраняет текстовый файл акта в папку acts/ и возвращает (путь, текст)."""
    os.makedirs(acts_dir, exist_ok=True)
    safe_name = re.sub(r'[<>:"/\\|?*]', "_", str(act_data["act_number"]))
    file_path = os.path.abspath(os.path.join(acts_dir, f"{safe_name}.txt"))
    text = format_act_text(act_data)

    with open(file_path, "w", encoding="utf-8") as fh:
        fh.write(text)

    return file_path, text


class ActPreviewWindow(tk.Toplevel):
    """Окно просмотра сформированного акта выдачи СКЗИ."""

    def __init__(
        self,
        master: tk.Misc,
        act_number: str,
        file_path: str,
        act_text: str,
    ) -> None:
        super().__init__(master)
        self._file_path = file_path

        self.title(f"Акт выдачи СКЗИ — {act_number}")
        self.minsize(620, 480)
        self.transient(master)
        self.grab_set()

        self._build_ui(act_text)
        center_window(self, 680, 540)
        self.bind("<Escape>", self._handle_escape)

    def _build_ui(self, act_text: str) -> None:
        container = ttk.Frame(self, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            container,
            text=f"Файл акта сохранён: {self._file_path}",
            font=("Segoe UI", 9),
        ).pack(anchor=tk.W, pady=(0, 8))

        text_frame = ttk.Frame(container)
        text_frame.pack(fill=tk.BOTH, expand=True)

        text_widget = tk.Text(
            text_frame,
            wrap=tk.NONE,
            font=("Consolas", 10),
            padx=10,
            pady=10,
        )
        text_widget.insert("1.0", act_text)
        text_widget.configure(state=tk.DISABLED)

        y_scroll = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=text_widget.yview)
        x_scroll = ttk.Scrollbar(text_frame, orient=tk.HORIZONTAL, command=text_widget.xview)
        text_widget.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        text_widget.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        text_frame.rowconfigure(0, weight=1)
        text_frame.columnconfigure(0, weight=1)

        btn_frame = ttk.Frame(container)
        btn_frame.pack(fill=tk.X, pady=(10, 0))

        ttk.Button(
            btn_frame,
            text="Открыть в Блокноте",
            command=self._open_in_notepad,
        ).pack(side=tk.LEFT)
        ttk.Button(btn_frame, text="Закрыть", command=self.destroy).pack(side=tk.RIGHT)

    def _handle_escape(self, _event: tk.Event[tk.Misc]) -> None:
        self.destroy()

    def _open_in_notepad(self) -> None:
        try:
            subprocess.Popen(["notepad.exe", self._file_path])
        except OSError as exc:
            messagebox.showerror(
                "Ошибка открытия файла",
                f"Не удалось открыть акт в Блокноте:\n{exc}",
                parent=self,
            )


class ActsHistoryWindow(tk.Toplevel):
    """Окно журнала оформленных актов выдачи СКЗИ."""

    COLUMNS: tuple[tuple[str, str, int], ...] = (
        ("act_number", "Номер акта", 120),
        ("act_date", "Дата", 95),
        ("user_fio", "Получатель", 200),
        ("skzi_name", "СКЗИ", 170),
        ("skzi_serial", "Серийный номер", 140),
    )

    def __init__(self, master: tk.Misc, current_user: dict[str, Any]) -> None:
        super().__init__(master)
        self._current_user = current_user
        self._acts_by_id: dict[int, dict[str, Any]] = {}

        self.title("Журнал актов выдачи СКЗИ")
        self.minsize(720, 400)
        self.transient(master)
        self.grab_set()

        self._build_ui()
        center_window(self, 780, 440)
        self.bind("<Escape>", self._handle_escape)
        self._load_acts()

    def _build_ui(self) -> None:
        container = ttk.Frame(self, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        table_frame = ttk.Frame(container)
        table_frame.pack(fill=tk.BOTH, expand=True)

        col_ids = [col[0] for col in self.COLUMNS]
        self._tree = ttk.Treeview(
            table_frame,
            columns=col_ids,
            show="headings",
            selectmode="browse",
        )
        for col_id, heading, width in self.COLUMNS:
            self._tree.heading(col_id, text=heading)
            anchor = tk.CENTER if col_id in ("act_number", "act_date") else tk.W
            self._tree.column(col_id, width=width, minwidth=80, anchor=anchor)

        y_scroll = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=y_scroll.set)
        self._tree.grid(row=0, column=0, sticky="nsew")
        self._tree.bind("<Double-1>", self._handle_double_click)
        y_scroll.grid(row=0, column=1, sticky="ns")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        btn_frame = ttk.Frame(container)
        btn_frame.pack(fill=tk.X, pady=(10, 0))

        ttk.Button(btn_frame, text="Просмотреть / выгрузить акт", command=self._open_selected).pack(
            side=tk.LEFT,
        )
        ttk.Button(btn_frame, text="Закрыть", command=self.destroy).pack(side=tk.RIGHT)

    def _handle_escape(self, _event: tk.Event[tk.Misc]) -> None:
        self.destroy()

    def _handle_double_click(self, event: tk.Event[tk.Misc]) -> None:
        if self._tree.identify_region(event.x, event.y) not in ("cell", "tree"):
            return
        self._open_selected()

    def _load_acts(self) -> None:
        try:
            acts = db.get_acts()
        except db.DatabaseError as exc:
            messagebox.showerror("Ошибка загрузки", str(exc), parent=self)
            return

        self._tree.delete(*self._tree.get_children())
        self._acts_by_id.clear()
        for act in acts:
            aid = int(act["id"])
            self._acts_by_id[aid] = act
            self._tree.insert(
                "",
                tk.END,
                iid=str(aid),
                values=(
                    act["act_number"],
                    act["act_date"],
                    act["user_fio"],
                    act["skzi_name"],
                    act["skzi_serial"],
                ),
            )

    def _open_selected(self) -> None:
        selected = self._tree.selection()
        if not selected:
            messagebox.showinfo("Журнал актов", "Выберите акт в списке.", parent=self)
            return

        act_data = dict(self._acts_by_id[int(selected[0])])
        act_data["issuer_fio"] = self._current_user["fio"]
        try:
            file_path, act_text = save_act_file(act_data)
        except OSError as exc:
            messagebox.showerror(
                "Ошибка сохранения акта",
                f"Не удалось записать файл акта:\n{exc}",
                parent=self,
            )
            return

        ActPreviewWindow(self, act_data["act_number"], file_path, act_text)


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
        ttk.Button(btn_frame, text="Оформить выдачу и акт", command=self._submit).pack(side=tk.LEFT)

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
