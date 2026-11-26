from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
ROLES = ((1, "Administrador"), (2, "Compras"), (3, "Bodega"), (4, "Vendedor"), (5, "Gerencia"))


def db_path() -> Path:
    return Path(os.getenv("LASPALMAS_DB", str(PACKAGE.parent / "datos" / "comercial_las_palmas.sqlite3")))


def connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def create_schema() -> None:
    with connect() as conn:
        conn.executescript((PACKAGE / "schema.sql").read_text(encoding="utf-8"))
        conn.executemany("INSERT OR IGNORE INTO rol(id_rol,nombre) VALUES (?, ?)", ROLES)


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return f"pbkdf2_sha256$310000${salt.hex()}${dk.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        alg, iterations, salt, expected = encoded.split("$")
        if alg != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations))
        return hmac.compare_digest(digest, bytes.fromhex(expected))
    except (TypeError, ValueError):
        return False



def bootstrap_admin() -> None:
    create_schema()
    with connect() as conn:
        admin = conn.execute(
            "SELECT id_usuario FROM usuario WHERE id_rol=1 ORDER BY id_usuario LIMIT 1"
        ).fetchone()
        if admin:
            conn.execute(
                "UPDATE usuario SET nombre=?, usuario=?, clave=?, activo=1 WHERE id_usuario=?",
                ("Administrador", "admin", "admin", admin["id_usuario"])
            )
        else:
            conn.execute(
                "INSERT INTO usuario (id_rol,nombre,usuario,clave) VALUES (?,?,?,?)",
                (1, "Administrador", "admin", "admin")
            )

