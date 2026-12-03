"""Подключение к базе данных SQLite и функции работы с данными «Учёт СКЗИ»."""

from __future__ import annotations

from contextlib import closing
import json
import os
import sqlite3
from typing import Any

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

SKZI_TYPES: tuple[str, ...] = ("токен", "криптопровайдер", "лицензия")
STATUS_IN_STOCK = "На складе"
STATUS_ISSUED = "Выдано"


class DatabaseError(Exception):
    """Ошибка доступа или целостности базы данных."""


def load_config() -> dict[str, str]:
    """Читает config.json (включая UTF-8 с BOM), возвращая значения по умолчанию при ошибке."""
    defaults = {
        "db_path": "skzi.db",
        "organization": "ООО «КриптоЗащита»",
    }
    if not os.path.isfile(CONFIG_PATH):
        return defaults

    try:
        with open(CONFIG_PATH, "r", encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return defaults

    if isinstance(data, dict):
        if isinstance(data.get("db_path"), str) and data["db_path"].strip():
            defaults["db_path"] = data["db_path"].strip()
        if isinstance(data.get("organization"), str) and data["organization"].strip():
            defaults["organization"] = data["organization"].strip()

    return defaults


def get_db_path() -> str:
    """Возвращает абсолютный путь к файлу БД SQLite."""
    raw_path = load_config()["db_path"]
    if os.path.isabs(raw_path):
        return raw_path
    return os.path.abspath(os.path.join(BASE_DIR, raw_path))


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    """Открывает соединение с существующей БД SQLite с включённой проверкой внешних ключей."""
    target_path = os.path.abspath(db_path) if db_path else get_db_path()
    if not os.path.isfile(target_path):
        raise DatabaseError(
            f"Файл базы данных не найден: {target_path}\n"
            "Создайте базу данных командой: python init_db.py"
        )

    try:
        conn = sqlite3.connect(target_path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn
    except sqlite3.Error as exc:
        raise DatabaseError(f"Не удалось подключиться к базе данных: {exc}") from exc


def verify_database(db_path: str | None = None) -> None:
    """Проверяет доступность файла БД и наличие обязательных таблиц."""
    required_tables = {"users", "skzi", "acts"}
    try:
        with closing(get_connection(db_path)) as conn:
            rows = conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
            existing = {row["name"] for row in rows}
    except sqlite3.Error as exc:
        raise DatabaseError(f"Ошибка проверки структуры базы данных: {exc}") from exc

    missing = sorted(required_tables - existing)
    if missing:
        raise DatabaseError(
            f"В базе данных отсутствуют таблицы: {', '.join(missing)}.\n"
            "Удалите повреждённый файл БД и выполните: python init_db.py"
        )


def get_skzi(
    owner_query: str = "",
    skzi_type: str = "",
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    """Возвращает записи СКЗИ с ФИО владельца и опциональной фильтрацией по владельцу и типу."""
    sql = """
        SELECT
            s.id,
            s.type,
            s.name,
            s.serial,
            s.cert_end,
            s.status,
            s.owner_id,
            u.fio AS owner_fio,
            s.issue_date
        FROM skzi s
        LEFT JOIN users u ON u.id = s.owner_id
    """
    params: list[Any] = []
    clean_type = skzi_type.strip()
    if clean_type and clean_type != "Все":
        sql += " WHERE s.type = ?"
        params.append(clean_type)

    sql += " ORDER BY s.id"

    try:
        with closing(get_connection(db_path)) as conn:
            rows = [dict(row) for row in conn.execute(sql, params).fetchall()]
    except sqlite3.Error as exc:
        raise DatabaseError(f"Ошибка чтения реестра СКЗИ: {exc}") from exc

    query_folded = owner_query.strip().casefold()
    if query_folded:
        rows = [
            item
            for item in rows
            if query_folded in (item["owner_fio"] or "").casefold()
        ]

    return rows


def add_skzi(
    skzi_type: str,
    name: str,
    serial: str,
    cert_end: str,
    db_path: str | None = None,
) -> int:
    """Добавляет новую запись СКЗИ со статусом «На складе»."""
    sql = """
        INSERT INTO skzi (type, name, serial, cert_end, status)
        VALUES (?, ?, ?, ?, ?)
    """
    try:
        with closing(get_connection(db_path)) as conn:
            with conn:
                cursor = conn.execute(
                    sql,
                    (skzi_type, name, serial, cert_end, STATUS_IN_STOCK),
                )
                return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        if "serial" in str(exc).lower() or "unique" in str(exc).lower():
            raise DatabaseError(
                f"СКЗИ с серийным номером «{serial}» уже существует в реестре."
            ) from exc
        raise DatabaseError(f"Ошибка целостности данных при добавлении СКЗИ: {exc}") from exc
    except sqlite3.Error as exc:
        raise DatabaseError(f"Ошибка добавления СКЗИ: {exc}") from exc


def update_skzi(
    skzi_id: int,
    skzi_type: str,
    name: str,
    serial: str,
    cert_end: str,
    db_path: str | None = None,
) -> None:
    """Обновляет основные реквизиты записи СКЗИ (только для статуса «На складе»)."""
    sql = """
        UPDATE skzi
        SET type = ?, name = ?, serial = ?, cert_end = ?
        WHERE id = ?
    """
    try:
        with closing(get_connection(db_path)) as conn:
            row = conn.execute("SELECT status FROM skzi WHERE id = ?", (skzi_id,)).fetchone()
            if row is None:
                raise DatabaseError("Запись СКЗИ не найдена в базе данных.")
            if row["status"] == STATUS_ISSUED:
                raise DatabaseError(
                    "Редактирование записи в статусе «Выдано» ограничено. "
                    "Смена владельца и даты выдачи выполняется через «Принять обратно»."
                )
            with conn:
                conn.execute(sql, (skzi_type, name, serial, cert_end, skzi_id))
    except sqlite3.IntegrityError as exc:
        if "serial" in str(exc).lower() or "unique" in str(exc).lower():
            raise DatabaseError(
                f"СКЗИ с серийным номером «{serial}» уже существует в реестре."
            ) from exc
        raise DatabaseError(f"Ошибка целостности данных при обновлении СКЗИ: {exc}") from exc
    except sqlite3.Error as exc:
        raise DatabaseError(f"Ошибка обновления СКЗИ: {exc}") from exc


def delete_skzi(skzi_id: int, db_path: str | None = None) -> None:
    """Удаляет запись СКЗИ (запрещено для выданных СКЗИ и записей с актами)."""
    try:
        with closing(get_connection(db_path)) as conn:
            row = conn.execute(
                "SELECT status FROM skzi WHERE id = ?",
                (skzi_id,),
            ).fetchone()
            if row is None:
                raise DatabaseError("Запись СКЗИ не найдена в базе данных.")

            if row["status"] == STATUS_ISSUED:
                raise DatabaseError(
                    "Нельзя удалить СКЗИ в статусе «Выдано» "
                    "(на запись ссылается акт выдачи).\n"
                    "Сначала выполните «Принять обратно»."
                )

            act_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM acts WHERE skzi_id = ?",
                (skzi_id,),
            ).fetchone()
            if act_row and act_row["cnt"] > 0:
                raise DatabaseError(
                    "Нельзя удалить СКЗИ: в истории сохранены акты выдачи, "
                    "ссылающиеся на эту запись (ограничение внешнего ключа)."
                )

            with conn:
                conn.execute("DELETE FROM skzi WHERE id = ?", (skzi_id,))
    except sqlite3.IntegrityError as exc:
        raise DatabaseError(
            "Удаление невозможно: на запись СКЗИ ссылаются акты выдачи."
        ) from exc
    except sqlite3.Error as exc:
        raise DatabaseError(f"Ошибка удаления СКЗИ: {exc}") from exc


def authenticate_user(
    login: str,
    password: str,
    db_path: str | None = None,
) -> dict[str, Any] | None:
    """Проверяет логин и пароль по таблице users и возвращает данные пользователя."""
    sql = """
        SELECT id, fio, department, position, login
        FROM users
        WHERE login = ? AND password = ?
    """
    try:
        with closing(get_connection(db_path)) as conn:
            row = conn.execute(sql, (login, password)).fetchone()
            return dict(row) if row is not None else None
    except sqlite3.Error as exc:
        raise DatabaseError(f"Ошибка проверки учётных данных: {exc}") from exc


def get_users(db_path: str | None = None) -> list[dict[str, Any]]:
    """Возвращает список всех пользователей из таблицы users."""
    sql = """
        SELECT id, fio, department, position, login
        FROM users
        ORDER BY fio
    """
    try:
        with closing(get_connection(db_path)) as conn:
            rows = conn.execute(sql).fetchall()
            return [dict(row) for row in rows]
    except sqlite3.Error as exc:
        raise DatabaseError(f"Ошибка чтения справочника пользователей: {exc}") from exc


def add_user(
    fio: str,
    department: str,
    position: str,
    login: str,
    password: str,
    db_path: str | None = None,
) -> int:
    """Добавляет нового пользователя в таблицу users."""
    sql = """
        INSERT INTO users (fio, department, position, login, password)
        VALUES (?, ?, ?, ?, ?)
    """
    try:
        with closing(get_connection(db_path)) as conn:
            with conn:
                cursor = conn.execute(sql, (fio, department, position, login, password))
                return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        if "login" in str(exc).lower() or "unique" in str(exc).lower():
            raise DatabaseError(f"Пользователь с логином «{login}» уже существует.") from exc
        raise DatabaseError(f"Ошибка целостности данных при добавлении пользователя: {exc}") from exc
    except sqlite3.Error as exc:
        raise DatabaseError(f"Ошибка добавления пользователя: {exc}") from exc


def update_user(
    user_id: int,
    fio: str,
    department: str,
    position: str,
    login: str,
    password: str = "",
    db_path: str | None = None,
) -> None:
    """Обновляет данные пользователя (пароль обновляется, только если указан новый)."""
    try:
        with closing(get_connection(db_path)) as conn:
            with conn:
                if password:
                    cursor = conn.execute(
                        "UPDATE users SET fio = ?, department = ?, position = ?, "
                        "login = ?, password = ? WHERE id = ?",
                        (fio, department, position, login, password, user_id),
                    )
                else:
                    cursor = conn.execute(
                        "UPDATE users SET fio = ?, department = ?, position = ?, "
                        "login = ? WHERE id = ?",
                        (fio, department, position, login, user_id),
                    )
                if cursor.rowcount == 0:
                    raise DatabaseError("Пользователь не найден в базе данных.")
    except sqlite3.IntegrityError as exc:
        if "login" in str(exc).lower() or "unique" in str(exc).lower():
            raise DatabaseError(f"Пользователь с логином «{login}» уже существует.") from exc
        raise DatabaseError(f"Ошибка целостности данных при обновлении пользователя: {exc}") from exc
    except sqlite3.Error as exc:
        raise DatabaseError(f"Ошибка обновления пользователя: {exc}") from exc


def _next_act_number(conn: sqlite3.Connection, act_date: str) -> str:
    """Генерирует следующий номер акта в формате АКТ-ГГГГ-NNN."""
    year = act_date[:4]
    prefix = f"АКТ-{year}-"
    rows = conn.execute(
        "SELECT act_number FROM acts WHERE act_number LIKE ?",
        (f"{prefix}%",),
    ).fetchall()

    max_seq = 0
    for row in rows:
        suffix = str(row["act_number"])[len(prefix):]
        if suffix.isdigit():
            max_seq = max(max_seq, int(suffix))

    return f"{prefix}{max_seq + 1:03d}"


def issue_skzi(
    skzi_id: int,
    user_id: int,
    issue_date: str,
    db_path: str | None = None,
) -> dict[str, Any]:
    """Выдаёт СКЗИ пользователю, меняет статус на «Выдано» и регистрирует акт в БД."""
    try:
        with closing(get_connection(db_path)) as conn:
            skzi_row = conn.execute(
                "SELECT id, type, name, serial, cert_end, status FROM skzi WHERE id = ?",
                (skzi_id,),
            ).fetchone()
            if skzi_row is None:
                raise DatabaseError("Запись СКЗИ не найдена в базе данных.")
            if skzi_row["status"] != STATUS_IN_STOCK:
                raise DatabaseError("Выдача невозможна: выбранное СКЗИ уже выдано.")

            user_row = conn.execute(
                "SELECT id, fio, department, position FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            if user_row is None:
                raise DatabaseError("Выбранный пользователь не найден в базе данных.")

            act_number = _next_act_number(conn, issue_date)

            with conn:
                conn.execute(
                    "UPDATE skzi SET status = ?, owner_id = ?, issue_date = ? WHERE id = ?",
                    (STATUS_ISSUED, user_id, issue_date, skzi_id),
                )
                conn.execute(
                    "INSERT INTO acts (act_number, act_date, user_id, skzi_id) "
                    "VALUES (?, ?, ?, ?)",
                    (act_number, issue_date, user_id, skzi_id),
                )

            return {
                "act_number": act_number,
                "act_date": issue_date,
                "organization": load_config()["organization"],
                "user_fio": user_row["fio"],
                "user_department": user_row["department"],
                "user_position": user_row["position"],
                "skzi_type": skzi_row["type"],
                "skzi_name": skzi_row["name"],
                "skzi_serial": skzi_row["serial"],
                "skzi_cert_end": skzi_row["cert_end"],
            }
    except sqlite3.Error as exc:
        raise DatabaseError(f"Ошибка при оформлении выдачи СКЗИ: {exc}") from exc


def return_skzi(skzi_id: int, db_path: str | None = None) -> None:
    """Принимает СКЗИ обратно на склад: меняет статус на «На складе» и очищает владельца."""
    try:
        with closing(get_connection(db_path)) as conn:
            row = conn.execute("SELECT status FROM skzi WHERE id = ?", (skzi_id,)).fetchone()
            if row is None:
                raise DatabaseError("Запись СКЗИ не найдена в базе данных.")
            if row["status"] != STATUS_ISSUED:
                raise DatabaseError("Выбранное СКЗИ уже находится на складе.")

            with conn:
                conn.execute(
                    "UPDATE skzi SET status = ?, owner_id = NULL, issue_date = NULL WHERE id = ?",
                    (STATUS_IN_STOCK, skzi_id),
                )
    except sqlite3.Error as exc:
        raise DatabaseError(f"Ошибка при оформлении приёма СКЗИ: {exc}") from exc


def get_acts(db_path: str | None = None) -> list[dict[str, Any]]:
    """Возвращает журнал оформленных актов выдачи СКЗИ."""
    sql = """
        SELECT
            a.id,
            a.act_number,
            a.act_date,
            u.fio AS user_fio,
            u.department AS user_department,
            u.position AS user_position,
            s.type AS skzi_type,
            s.name AS skzi_name,
            s.serial AS skzi_serial,
            s.cert_end AS skzi_cert_end
        FROM acts a
        JOIN users u ON u.id = a.user_id
        JOIN skzi s ON s.id = a.skzi_id
        ORDER BY a.id DESC
    """
    try:
        with closing(get_connection(db_path)) as conn:
            rows = conn.execute(sql).fetchall()
            org = load_config()["organization"]
            result = []
            for row in rows:
                item = dict(row)
                item["organization"] = org
                result.append(item)
            return result
    except sqlite3.Error as exc:
        raise DatabaseError(f"Ошибка чтения журнала актов: {exc}") from exc
