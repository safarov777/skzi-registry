"""Инициализация базы данных SQLite (skzi.db) и наполнение тестовыми данными."""

from __future__ import annotations

from contextlib import closing
import json
import os
import sqlite3
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

SCHEMA_SQL = """
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fio TEXT NOT NULL,
    department TEXT NOT NULL,
    position TEXT NOT NULL,
    login TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL
);

CREATE TABLE skzi (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL,
    name TEXT NOT NULL,
    serial TEXT NOT NULL UNIQUE,
    cert_end TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'На складе',
    owner_id INTEGER,
    issue_date TEXT,
    FOREIGN KEY (owner_id) REFERENCES users(id)
);

CREATE TABLE acts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    act_number TEXT NOT NULL UNIQUE,
    act_date TEXT NOT NULL,
    user_id INTEGER,
    skzi_id INTEGER,
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (skzi_id) REFERENCES skzi(id)
);
"""

SEED_USERS = [
    ("Сафаров Артур Русланович", "Отдел ИБ", "Администратор учёта СКЗИ", "admin", "admin123"),
    ("Иванов Алексей Петрович", "Бухгалтерия", "Главный бухгалтер", "ivanov", "user123"),
    ("Петрова Елена Сергеевна", "Отдел кадров", "Ведущий специалист", "petrova", "user123"),
    ("Сидоров Дмитрий Николаевич", "ИТ-отдел", "Системный администратор", "sidorov", "user123"),
    ("Кузнецова Мария Игоревна", "Юридический отдел", "Юрисконсульт", "kuznetsova", "user123"),
]

SEED_SKZI = [
    ("токен", "Рутокен ЭЦП 2.0", "RT20-2026-0001", "2028-06-30", "Выдано", 2, "2026-11-15"),
    ("токен", "Рутокен ЭЦП 2.0", "RT20-2026-0002", "2028-06-30", "На складе", None, None),
    ("токен", "JaCarta PKI", "JCPK-2026-0003", "2027-12-31", "Выдано", 3, "2026-11-20"),
    ("токен", "JaCarta PKI", "JCPK-2026-0004", "2027-12-31", "На складе", None, None),
    ("токен", "EToken PRO", "ETPR-2026-0005", "2027-09-15", "На складе", None, None),
    ("токен", "EToken PRO", "ETPR-2026-0006", "2027-09-15", "На складе", None, None),
    ("криптопровайдер", "КриптоПро CSP 5.0", "CP50-2026-0007", "2028-03-01", "На складе", None, None),
    ("лицензия", "Лицензия КриптоПро CSP 5.0", "CPLC-2026-0008", "2027-12-01", "На складе", None, None),
    ("криптопровайдер", "ViPNet CSP 4.4", "VN44-2026-0009", "2028-01-20", "На складе", None, None),
]

SEED_ACTS = [
    ("АКТ-2026-001", "2026-11-15", 2, 1),
    ("АКТ-2026-002", "2026-11-20", 3, 3),
]


def resolve_db_path() -> str:
    """Определяет путь к файлу БД из config.json (по умолчанию skzi.db)."""
    db_path = "skzi.db"
    if os.path.isfile(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8-sig") as fh:
                data = json.load(fh)
            if isinstance(data, dict) and isinstance(data.get("db_path"), str) and data["db_path"].strip():
                db_path = data["db_path"].strip()
        except (OSError, json.JSONDecodeError):
            pass

    if os.path.isabs(db_path):
        return db_path
    return os.path.abspath(os.path.join(BASE_DIR, db_path))


def init_database(db_path: str | None = None) -> None:
    """Создаёт БД и заполняет тестовыми данными, если файл БД ещё не существует."""
    target_path = os.path.abspath(db_path) if db_path else resolve_db_path()

    if os.path.exists(target_path):
        print(f"База данных уже существует: {target_path}. Изменения не внесены.")
        return

    parent_dir = os.path.dirname(target_path)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)

    try:
        with closing(sqlite3.connect(target_path)) as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            with conn:
                conn.executescript(SCHEMA_SQL)
                conn.executemany(
                    "INSERT INTO users (fio, department, position, login, password) "
                    "VALUES (?, ?, ?, ?, ?)",
                    SEED_USERS,
                )
                conn.executemany(
                    "INSERT INTO skzi (type, name, serial, cert_end, status, owner_id, issue_date) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    SEED_SKZI,
                )
                conn.executemany(
                    "INSERT INTO acts (act_number, act_date, user_id, skzi_id) "
                    "VALUES (?, ?, ?, ?)",
                    SEED_ACTS,
                )
    except Exception:
        if os.path.exists(target_path):
            try:
                os.remove(target_path)
            except OSError:
                pass
        raise

    print(f"База данных успешно создана и заполнена тестовыми данными: {target_path}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        init_database()
    except (sqlite3.Error, OSError) as exc:
        print(f"Ошибка инициализации БД: {exc}", file=sys.stderr)
        sys.exit(1)
