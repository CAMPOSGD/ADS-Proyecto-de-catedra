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


class DatabaseConnection(sqlite3.Connection):
    """Confirmar o revertir la transacción y liberar el archivo en Windows."""

    def __exit__(self, *args):
        try:
            return super().__exit__(*args)
        finally:
            self.close()


def connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10, factory=DatabaseConnection)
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
        if not admin:
            conn.execute(
                "INSERT INTO usuario (id_rol,nombre,usuario,clave) VALUES (?,?,?,?)",
                (1, "Administrador", "admin", hash_password("admin"))
            )


def authenticate(username: str, password: str):
    """Aceptar cuentas heredadas y migrar su clave al iniciar sesión correctamente."""
    with connect() as conn:
        user = conn.execute(
            "SELECT id_usuario, clave FROM usuario WHERE usuario=? AND activo=1",
            (username.strip(),),
        ).fetchone()
        if user is None:
            return None
        encoded = user["clave"]
        if encoded.startswith("pbkdf2_sha256$"):
            valid = verify_password(password, encoded)
        else:
            valid = hmac.compare_digest(password.encode(), encoded.encode())
            if valid:
                conn.execute("UPDATE usuario SET clave=? WHERE id_usuario=?",
                             (hash_password(password), user["id_usuario"]))
        return user["id_usuario"] if valid else None


def session_secret() -> str:
    configured = os.getenv("LASPALMAS_SESSION_SECRET")
    if configured:
        return configured
    path = db_path().parent / ".session_secret"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as stream:
            stream.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    secret = path.read_text(encoding="utf-8").strip()
    if not secret:
        raise ValueError("El archivo de sesión está vacío")
    return secret

