from __future__ import annotations

import os
import sqlite3
import re

os.environ["LASPALMAS_SESSION_SECRET"] = "test-key-only-not-for-production"

from fastapi.testclient import TestClient
from app.core import bootstrap_admin, connect
from app.main import app


def new_client(monkeypatch, tmp_path):
    monkeypatch.setenv("LASPALMAS_DB", str(tmp_path / "test.sqlite3"))
    bootstrap_admin()
    client = TestClient(app)
    page = client.get("/ingresar")
    assert page.status_code == 200
    csrf = re.search(r'name="csrf" value="([^"]+)"', page.text).group(1)
    r = client.post("/ingresar", data={"csrf": csrf, "usuario": "admin", "clave": "admin"}, follow_redirects=False)
    assert r.status_code == 303
    return client


def token(client, url):
    r = client.get(url)
    assert r.status_code == 200
    return re.search(r'name="csrf" value="([^"]+)"', r.text).group(1)


def test_schema_and_product_workflow(monkeypatch, tmp_path):
    client = new_client(monkeypatch, tmp_path)
    with connect() as db:
        names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert len(names - {"sqlite_sequence"}) == 15
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM producto").fetchone()[0] == 0
        try:
            db.execute("INSERT INTO existencia(id_producto,cantidad) VALUES (1000,-1)")
            assert False, "Se permitió stock negativo"
        except sqlite3.IntegrityError:
            pass
    csrf = token(client, "/catalogos")
    for tipo, nombre in (("categoria","Refrigeradoras"),("marca","Mabe")):
        r = client.post("/catalogos", data={"csrf": csrf, "tipo":tipo,"nombre":nombre}, follow_redirects=False)
        assert r.status_code == 303
    csrf = token(client, "/productos/nuevo")
    product = {"csrf":csrf,"codigo":"REF-001","nombre":"Refrigeradora 12 pies","modelo":"REF12","precio_venta":"459.90","id_categoria":"1","id_marca":"1","existencia_minima":"3"}
    r = client.post("/productos/nuevo", data=product, follow_redirects=False)
    assert r.status_code == 303
    assert "REF-001" in client.get("/productos").text
    assert "Stock bajo" in client.get("/inventario").text
    with connect() as db:
        row = db.execute("SELECT p.codigo,e.cantidad FROM producto p JOIN existencia e USING(id_producto)").fetchone()
        assert tuple(row) == ("REF-001",0)
        try:
            db.execute("UPDATE existencia SET cantidad=-1 WHERE id_producto=1")
            assert False, "La BD permitió existencias negativas"
        except sqlite3.IntegrityError:
            pass
    duplicate = client.post("/productos/nuevo", data=product)
    assert "Ya existe un producto con ese código" in duplicate.text
    assert "UNIQUE constraint failed" not in duplicate.text
    bad = dict(product, codigo="REF-002", precio_venta="-1")
    assert "no negativo" in client.post("/productos/nuevo", data=bad).text
    assert client.post("/productos/nuevo", data=dict(product,csrf="falso")).status_code == 403
    editcsrf = token(client,"/productos/1/editar")
    edit = dict(product, csrf=editcsrf,nombre="Refrigeradora 14 pies")
    assert client.post("/productos/1/editar",data=edit,follow_redirects=False).status_code == 303
    assert "Refrigeradora 14 pies" in client.get("/productos").text
    offcsrf = token(client,"/productos")
    assert client.post("/productos/1/estado",data={"csrf":offcsrf},follow_redirects=False).status_code == 303
    assert "Inactivo" in client.get("/productos").text


def test_login_denied_and_admin_only(monkeypatch, tmp_path):
    client = new_client(monkeypatch, tmp_path)
    csrf = token(client, "/productos")
    client.post("/salir", data={"csrf": csrf}, follow_redirects=False)
    csrf = token(client, "/ingresar")
    bad = client.post("/ingresar", data={"csrf": csrf, "usuario": "admin", "clave": "incorrecta"})
    assert "Credenciales incorrectas" in bad.text
    another = client.post("/ingresar", data={"csrf": csrf, "usuario": "vendedor", "clave": "admin"})
    assert "Credenciales incorrectas" in another.text
    ok = client.post("/ingresar", data={"csrf": csrf, "usuario": "admin", "clave": "admin"}, follow_redirects=False)
    assert ok.status_code == 303
    assert client.get("/productos/nuevo").status_code == 200
