"""Главное окно приложения с реестром СКЗИ (требование R2)."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any

import db
from ui.act_window import (
    ActPreviewWindow,
    ActsHistoryWindow,
    IssueSkziDialog,
    save_act_file,
)
from ui.login_window import center_window
from ui.skzi_form import SkziForm
from ui.user_form import UsersWindow


class MainWindow(ttk.Frame):
    """Главное окно с таблицей реестра СКЗИ и панелью действий."""

    COLUMNS: tuple[tuple[str, str, int], ...] = (
        ("type", "Тип", 130),
        ("name", "Наименование", 200),
        ("serial", "Серийный номер", 145),
        ("cert_end", "Сертификат до", 115),
        ("status", "Статус", 105),
        ("owner", "Владелец", 210),
        ("issue_date", "Дата выдачи", 105),
    )

    def __init__(self, master: tk.Tk, current_user: dict[str, Any]) -> None:
        super().__init__(master, padding=12)
        self._root = master
        self._current_user = current_user
        self._records_by_id: dict[int, dict[str, Any]] = {}

        self._root.title(f"Учёт СКЗИ — {current_user['fio']}")
        self._root.resizable(True, True)
        self._root.minsize(920, 520)
        center_window(self._root, 1080, 600)

        self._status_var = tk.StringVar(value="")
        self._search_var = tk.StringVar(value="")
        self._type_filter_var = tk.StringVar(value="Все")

        self._build_ui()
        self._search_var.trace_add("write", self._on_filter_change)
        self.pack(fill=tk.BOTH, expand=True)
        self.refresh_table()

    def _build_ui(self) -> None:
        header = ttk.Frame(self)
        header.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(
            header,
            text="Реестр средств криптографической защиты информации (СКЗИ)",
            font=("Segoe UI", 12, "bold"),
        ).pack(side=tk.LEFT)

        ttk.Label(
            header,
            text=f"Пользователь: {self._current_user['fio']}",
            font=("Segoe UI", 9),
        ).pack(side=tk.RIGHT)

        toolbar = ttk.Frame(self)
        toolbar.pack(fill=tk.X, pady=(0, 8))

        ttk.Button(toolbar, text="Добавить СКЗИ", command=self._add_skzi).pack(
            side=tk.LEFT,
            padx=(0, 6),
        )
        ttk.Button(toolbar, text="Редактировать", command=self._edit_selected).pack(
            side=tk.LEFT,
            padx=(0, 6),
        )
        ttk.Button(toolbar, text="Удалить", command=self._delete_selected).pack(
            side=tk.LEFT,
            padx=(0, 6),
        )
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)
        ttk.Button(toolbar, text="Выдать СКЗИ", command=self._issue_selected).pack(
            side=tk.LEFT,
            padx=(0, 6),
        )
        ttk.Button(toolbar, text="Принять обратно", command=self._return_selected).pack(
            side=tk.LEFT,
            padx=(0, 6),
        )
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)
        ttk.Button(toolbar, text="Пользователи", command=self._open_users).pack(
            side=tk.LEFT,
            padx=(0, 6),
        )
        ttk.Button(toolbar, text="Акты выдачи", command=self._open_acts).pack(
            side=tk.LEFT,
            padx=(0, 6),
        )
        ttk.Button(toolbar, text="Обновить", command=self.refresh_table).pack(side=tk.RIGHT)

        filter_bar = ttk.Frame(self)
        filter_bar.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(filter_bar, text="Поиск по ФИО владельца:").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Entry(filter_bar, textvariable=self._search_var, width=28).pack(
            side=tk.LEFT,
            padx=(0, 14),
        )

        ttk.Label(filter_bar, text="Тип СКЗИ:").pack(side=tk.LEFT, padx=(0, 6))
        type_combo = ttk.Combobox(
            filter_bar,
            textvariable=self._type_filter_var,
            values=("Все", *db.SKZI_TYPES),
            state="readonly",
            width=18,
        )
        type_combo.pack(side=tk.LEFT, padx=(0, 10))
        type_combo.bind("<<ComboboxSelected>>", self._on_type_selected)

        ttk.Button(filter_bar, text="Сбросить", command=self._reset_filters).pack(side=tk.LEFT)

        table_frame = ttk.Frame(self)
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
            anchor = tk.CENTER if col_id in ("cert_end", "status", "issue_date") else tk.W
            self._tree.column(col_id, width=width, minwidth=80, anchor=anchor)

        y_scroll = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self._tree.yview)
        x_scroll = ttk.Scrollbar(table_frame, orient=tk.HORIZONTAL, command=self._tree.xview)
        self._tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self._tree.grid(row=0, column=0, sticky="nsew")
        self._tree.bind("<Double-1>", self._handle_double_click)
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        status_bar = ttk.Label(
            self,
            textvariable=self._status_var,
            anchor=tk.W,
            relief=tk.SUNKEN,
            padding=(6, 3),
        )
        status_bar.pack(fill=tk.X, pady=(8, 0))

    def _get_selected_record(self) -> dict[str, Any] | None:
        selected = self._tree.selection()
        if not selected:
            return None
        return self._records_by_id.get(int(selected[0]))

    def _handle_double_click(self, event: tk.Event[tk.Misc]) -> None:
        if self._tree.identify_region(event.x, event.y) not in ("cell", "tree"):
            return
        self._edit_selected()

    def _add_skzi(self) -> None:
        SkziForm(self._root, on_saved=self.refresh_table)

    def _edit_selected(self) -> None:
        record = self._get_selected_record()
        if record is None:
            messagebox.showinfo(
                "Редактирование СКЗИ",
                "Выберите запись СКЗИ в таблице.",
                parent=self._root,
            )
            return

        if record["status"] == db.STATUS_ISSUED:
            messagebox.showwarning(
                "Редактирование ограничено",
                "Запись СКЗИ находится в статусе «Выдано».\n"
                "Изменение владельца и даты выдачи выполняется через «Принять обратно».",
                parent=self._root,
            )
            return

        SkziForm(self._root, on_saved=self.refresh_table, record=record)

    def _open_users(self) -> None:
        UsersWindow(self._root, on_changed=self.refresh_table)

    def _open_acts(self) -> None:
        ActsHistoryWindow(self._root, current_user=self._current_user)

    def _issue_selected(self) -> None:
        record = self._get_selected_record()
        if record is None:
            messagebox.showinfo(
                "Выдача СКЗИ",
                "Выберите запись СКЗИ со статусом «На складе».",
                parent=self._root,
            )
            return

        if record["status"] != db.STATUS_IN_STOCK:
            messagebox.showwarning(
                "Выдача невозможна",
                "Выбранное СКЗИ уже выдано пользователю.",
                parent=self._root,
            )
            return

        IssueSkziDialog(
            self._root,
            skzi_record=record,
            current_user=self._current_user,
            on_issued=self._on_skzi_issued,
        )

    def _on_skzi_issued(self, act_data: dict[str, Any]) -> None:
        self.refresh_table()
        try:
            file_path, act_text = save_act_file(act_data)
        except OSError as exc:
            messagebox.showerror(
                "Ошибка сохранения акта",
                f"СКЗИ выдано (акт № {act_data['act_number']}), "
                f"но не удалось сохранить файл акта:\n{exc}",
                parent=self._root,
            )
            return

        ActPreviewWindow(self._root, act_data["act_number"], file_path, act_text)

    def _return_selected(self) -> None:
        record = self._get_selected_record()
        if record is None:
            messagebox.showinfo(
                "Приём СКЗИ",
                "Выберите запись СКЗИ со статусом «Выдано».",
                parent=self._root,
            )
            return

        if record["status"] != db.STATUS_ISSUED:
            messagebox.showinfo(
                "Приём СКЗИ",
                "Выбранное СКЗИ уже находится на складе.",
                parent=self._root,
            )
            return

        confirmed = messagebox.askyesno(
            "Подтверждение приёма",
            f"Принять СКЗИ «{record['name']}» (серийный № {record['serial']}) "
            f"обратно от {record['owner_fio'] or 'пользователя'}?",
            parent=self._root,
        )
        if not confirmed:
            return

        try:
            db.return_skzi(int(record["id"]))
        except db.DatabaseError as exc:
            messagebox.showerror("Ошибка приёма СКЗИ", str(exc), parent=self._root)
            return

        self.refresh_table()
        messagebox.showinfo(
            "СКЗИ принято",
            f"СКЗИ «{record['name']}» возвращено на склад.",
            parent=self._root,
        )

    def _on_filter_change(self, *_args: object) -> None:
        self.refresh_table()

    def _on_type_selected(self, _event: tk.Event[tk.Misc]) -> None:
        self.refresh_table()

    def _reset_filters(self) -> None:
        self._type_filter_var.set("Все")
        if self._search_var.get():
            self._search_var.set("")
        else:
            self.refresh_table()

    def refresh_table(self) -> None:
        """Обновляет таблицу СКЗИ актуальными данными из базы данных."""
        try:
            records = db.get_skzi(
                owner_query=self._search_var.get(),
                skzi_type=self._type_filter_var.get(),
            )
        except db.DatabaseError as exc:
            messagebox.showerror("Ошибка загрузки данных", str(exc), parent=self._root)
            return

        self._tree.delete(*self._tree.get_children())
        self._records_by_id.clear()

        for item in records:
            item_id = int(item["id"])
            self._records_by_id[item_id] = item
            self._tree.insert(
                "",
                tk.END,
                iid=str(item_id),
                values=(
                    item["type"],
                    item["name"],
                    item["serial"],
                    item["cert_end"],
                    item["status"],
                    item["owner_fio"] or "—",
                    item["issue_date"] or "—",
                ),
            )

        org = db.load_config()["organization"]
        self._status_var.set(f"Записей в реестре: {len(records)}  |  Организация: {org}")

    def _delete_selected(self) -> None:
        record = self._get_selected_record()
        if record is None:
            messagebox.showinfo(
                "Удаление СКЗИ",
                "Выберите запись СКЗИ в таблице.",
                parent=self._root,
            )
            return

        if record["status"] == db.STATUS_ISSUED:
            messagebox.showwarning(
                "Удаление запрещено",
                "Нельзя удалить СКЗИ в статусе «Выдано» "
                "(на запись ссылается акт выдачи).\n"
                "Сначала выполните приём СКЗИ обратно.",
                parent=self._root,
            )
            return

        confirmed = messagebox.askyesno(
            "Подтверждение удаления",
            f"Удалить запись СКЗИ «{record['name']}» (серийный № {record['serial']})?",
            parent=self._root,
        )
        if not confirmed:
            return

        try:
            db.delete_skzi(int(record["id"]))
        except db.DatabaseError as exc:
            messagebox.showerror("Ошибка удаления", str(exc), parent=self._root)
            return

        self.refresh_table()
