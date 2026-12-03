"""Форма добавления и редактирования записи СКЗИ (требования R3, R4)."""

from __future__ import annotations

from datetime import date, datetime
import re
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable

import db
from ui.login_window import center_window

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validate_skzi_fields(
    skzi_type: str,
    name: str,
    serial: str,
    cert_end: str,
) -> str | None:
    """Проверяет поля формы СКЗИ и возвращает текст ошибки или None."""
    if skzi_type not in db.SKZI_TYPES:
        return f"Выберите корректный тип СКЗИ: {', '.join(db.SKZI_TYPES)}."

    if not name:
        return "Поле «Наименование» не может быть пустым."

    if not serial:
        return "Поле «Серийный номер» не может быть пустым."

    if len(serial) < 6:
        return "Серийный номер должен содержать не менее 6 символов."

    if not cert_end:
        return "Укажите дату окончания сертификата в формате ГГГГ-ММ-ДД."

    if not _DATE_RE.match(cert_end):
        return "Дата окончания сертификата должна быть в формате ГГГГ-ММ-ДД (например, 2027-12-31)."

    try:
        parsed_date = datetime.strptime(cert_end, "%Y-%m-%d").date()
    except ValueError:
        return "Указана несуществующая календарная дата окончания сертификата."

    if parsed_date < date.today():
        return "Дата окончания сертификата не может быть в прошлом."

    return None


class SkziForm(tk.Toplevel):
    """Модальное окно добавления или редактирования записи СКЗИ."""

    def __init__(
        self,
        master: tk.Misc,
        on_saved: Callable[[], None],
        record: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(master)
        self._on_saved = on_saved
        self._record = record

        is_edit = record is not None
        self.title("Редактирование СКЗИ" if is_edit else "Добавление СКЗИ")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()

        self._type_var = tk.StringVar(value=record["type"] if is_edit else db.SKZI_TYPES[0])
        self._name_var = tk.StringVar(value=record["name"] if is_edit else "")
        self._serial_var = tk.StringVar(value=record["serial"] if is_edit else "")
        self._cert_end_var = tk.StringVar(value=record["cert_end"] if is_edit else "")

        self._build_ui()
        center_window(self, 440, 260)

        self.bind("<Return>", self._handle_enter)
        self.bind("<Escape>", self._handle_escape)
        self._name_entry.focus_set()

    def _build_ui(self) -> None:
        container = ttk.Frame(self, padding=18)
        container.pack(fill=tk.BOTH, expand=True)
        container.columnconfigure(1, weight=1)

        ttk.Label(container, text="Тип СКЗИ:").grid(row=0, column=0, sticky=tk.W, pady=6, padx=(0, 10))
        type_combo = ttk.Combobox(
            container,
            textvariable=self._type_var,
            values=db.SKZI_TYPES,
            state="readonly",
        )
        type_combo.grid(row=0, column=1, sticky=tk.EW, pady=6)

        ttk.Label(container, text="Наименование:").grid(row=1, column=0, sticky=tk.W, pady=6, padx=(0, 10))
        self._name_entry = ttk.Entry(container, textvariable=self._name_var)
        self._name_entry.grid(row=1, column=1, sticky=tk.EW, pady=6)

        ttk.Label(container, text="Серийный номер:").grid(row=2, column=0, sticky=tk.W, pady=6, padx=(0, 10))
        ttk.Entry(container, textvariable=self._serial_var).grid(row=2, column=1, sticky=tk.EW, pady=6)

        ttk.Label(container, text="Сертификат до (ГГГГ-ММ-ДД):").grid(
            row=3,
            column=0,
            sticky=tk.W,
            pady=6,
            padx=(0, 10),
        )
        ttk.Entry(container, textvariable=self._cert_end_var).grid(row=3, column=1, sticky=tk.EW, pady=6)

        btn_frame = ttk.Frame(container)
        btn_frame.grid(row=4, column=0, columnspan=2, sticky=tk.E, pady=(16, 0))

        ttk.Button(btn_frame, text="Отмена", command=self.destroy).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(btn_frame, text="Сохранить", command=self._save).pack(side=tk.LEFT)

    def _handle_enter(self, _event: tk.Event[tk.Misc]) -> None:
        self._save()

    def _handle_escape(self, _event: tk.Event[tk.Misc]) -> None:
        self.destroy()

    def _save(self) -> None:
        skzi_type = self._type_var.get().strip()
        name = self._name_var.get().strip()
        serial = self._serial_var.get().strip()
        cert_end = self._cert_end_var.get().strip()

        error = validate_skzi_fields(skzi_type, name, serial, cert_end)
        if error is not None:
            messagebox.showwarning("Ошибка валидации", error, parent=self)
            return

        try:
            if self._record is None:
                db.add_skzi(skzi_type, name, serial, cert_end)
            else:
                db.update_skzi(int(self._record["id"]), skzi_type, name, serial, cert_end)
        except db.DatabaseError as exc:
            messagebox.showerror("Ошибка сохранения", str(exc), parent=self)
            return

        self._on_saved()
        self.destroy()
