import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.core import authenticate, bootstrap_admin, connect, hash_password, verify_password
from app.main import app
from test_app import new_client, token


def test_initialization_preserves_admin_and_data(monkeypatch, tmp_path):
    monkeypatch.setenv("LASPALMAS_DB", str(tmp_path / "app.sqlite3"))
    bootstrap_admin()
    with connect() as db:
        assert verify_password("admin", db.execute("SELECT clave FROM usuario").fetchone()[0])
        db.execute("UPDATE usuario SET usuario='encargado', clave=?, activo=0",
                   (hash_password("otra-clave"),))
        db.execute("INSERT INTO categoria(nombre) VALUES ('Existente')")
    bootstrap_admin()
    with connect() as db:
        row = db.execute("SELECT usuario,clave,activo FROM usuario").fetchone()
        assert row[0] == "encargado" and row[2] == 0
        assert verify_password("otra-clave", row[1])
        assert db.execute("SELECT COUNT(*) FROM categoria").fetchone()[0] == 1


def test_legacy_password_migrates_only_after_success(monkeypatch, tmp_path):
    monkeypatch.setenv("LASPALMAS_DB", str(tmp_path / "legacy.sqlite3"))
    bootstrap_admin()
    with connect() as db:
        db.execute("UPDATE usuario SET clave='heredada'")
    assert authenticate("admin", "incorrecta") is None
    with connect() as db:
        assert db.execute("SELECT clave FROM usuario").fetchone()[0] == "heredada"
    assert authenticate("ADMIN", "heredada") == 1
    with connect() as db:
        encoded = db.execute("SELECT clave FROM usuario").fetchone()[0]
        assert encoded != "heredada" and verify_password("heredada", encoded)
    assert authenticate("admin", "heredada") == 1
    with connect() as db:
        db.execute("UPDATE usuario SET activo=0")
    assert authenticate("admin", "heredada") is None


def test_connection_closes_and_rolls_back(monkeypatch, tmp_path):
    monkeypatch.setenv("LASPALMAS_DB", str(tmp_path / "close.sqlite3"))
    bootstrap_admin()
    with pytest.raises(RuntimeError):
        with connect() as db:
            db.execute("INSERT INTO categoria(nombre) VALUES ('No guardar')")
            raise RuntimeError("Interrumpir transacción")
    with pytest.raises(sqlite3.ProgrammingError):
        db.execute("SELECT 1")
    with connect() as reopened:
        assert reopened.execute("SELECT COUNT(*) FROM categoria").fetchone()[0] == 0


def test_edit_error_keeps_edit_mode_and_values(monkeypatch, tmp_path):
    client = new_client(monkeypatch, tmp_path)
    with connect() as db:
        db.execute("INSERT INTO categoria(nombre) VALUES ('General')")
        db.execute("INSERT INTO marca(nombre) VALUES ('General')")
        db.execute("INSERT INTO producto(codigo,nombre,precio_venta,id_categoria,id_marca) VALUES ('P1','Original',10,1,1)")
        db.execute("INSERT INTO existencia(id_producto,cantidad) VALUES (1,5)")
    payload = dict(csrf=token(client, "/productos/1/editar"), codigo="P1", nombre="Corregido",
                   precio_venta="-1", id_categoria=1, id_marca=1, existencia_minima=0)
    response = client.post("/productos/1/editar", data=payload)
    assert response.status_code == 200
    assert "Editar producto" in response.text and 'value="Corregido"' in response.text
    payload["precio_venta"] = "15.50"
    assert client.post("/productos/1/editar", data=payload, follow_redirects=False).status_code == 303
    with connect() as db:
        assert db.execute("SELECT COUNT(*) FROM producto").fetchone()[0] == 1
        assert db.execute("SELECT nombre FROM producto").fetchone()[0] == "Corregido"
        assert db.execute("SELECT cantidad FROM existencia").fetchone()[0] == 5
    assert client.post("/productos/999/editar", data=payload).status_code == 404


def test_fresh_install_starts_with_login(monkeypatch, tmp_path):
    monkeypatch.setenv("LASPALMAS_DB", str(tmp_path / "fresh.sqlite3"))
    with TestClient(app) as client:
        assert client.get("/ingresar").status_code == 200
        assert authenticate("admin", "admin") == 1
