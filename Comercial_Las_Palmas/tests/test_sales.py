from __future__ import annotations

import os
import re

os.environ["LASPALMAS_SESSION_SECRET"] = "key-for-sales-tests-only-xxxxxxxxxxxx"

from fastapi.testclient import TestClient
from app.core import bootstrap_admin, connect
from app.main import app


def token(body):
    return re.search(r'name="csrf" value="([^"]+)"', body).group(1)


def prepare(client):
    csrf = token(client.get("/ingresar").text)
    result = client.post("/ingresar", data={"usuario": "admin", "clave": "admin", "csrf": csrf}, follow_redirects=False)
    assert result.status_code == 303
    with connect() as conn:
        conn.execute("INSERT INTO categoria(nombre) VALUES ('Refrigeradoras')")
        conn.execute("INSERT INTO marca(nombre) VALUES ('Samsung')")
        conn.execute("INSERT INTO producto(codigo,nombre,id_categoria,id_marca,precio_venta,existencia_minima) VALUES ('REF-001','Refrigeradora gris',1,1,800,2)")
        conn.execute("INSERT INTO producto(codigo,nombre,id_categoria,id_marca,precio_venta,existencia_minima) VALUES ('REF-002','Refrigeradora azul',1,1,95,2)")
        conn.execute("INSERT INTO existencia(id_producto,cantidad) VALUES (1,1)")
        conn.execute("INSERT INTO existencia(id_producto,cantidad) VALUES (2,2)")


def test_sales_full_flow(monkeypatch, tmp_path):
    monkeypatch.setenv("LASPALMAS_DB", str(tmp_path / "sales.sqlite3"))
    bootstrap_admin()
    client = TestClient(app)
    prepare(client)
    assert client.get("/ventas").status_code == 200
    assert client.get("/clientes").status_code == 200
    csrf = token(client.get("/clientes").text)
    saved = client.post("/clientes", data={"csrf": csrf, "nombre": "Cliente de prueba", "telefono": "7777-1111"}, follow_redirects=False)
    assert saved.status_code == 303
    form = client.get("/ventas/nueva")
    assert form.status_code == 200
    csrf = token(form.text)
    payload = {"csrf": csrf, "cliente_id": "1", "producto_id": ["1"], "cantidad": ["2"]}
    bad = client.post("/ventas/nueva", data=payload)
    assert bad.status_code == 200
    assert "Existencias insuficientes" in bad.text
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM venta").fetchone()[0] == 0
        assert conn.execute("SELECT cantidad FROM existencia WHERE id_producto=1").fetchone()[0] == 1
    payload["cantidad"] = ["1"]
    saved = client.post("/ventas/nueva", data=payload, follow_redirects=False)
    assert saved.status_code == 303, saved.text[:400]
    assert "/ventas/1" in saved.headers["location"]
    receipt = client.get("/ventas/1")
    assert receipt.status_code == 200
    assert "$800.00" in receipt.text
    with connect() as conn:
        assert conn.execute("SELECT cantidad FROM existencia WHERE id_producto=1").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM venta").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM detalle_venta").fetchone()[0] == 1
        movement = conn.execute("SELECT tipo,cantidad,id_venta FROM movimiento_inventario").fetchone()
        assert tuple(movement) == ("SALIDA",1,1)
    assert 'href="/ventas/1"' in client.get("/clientes/1/historial").text
    csrf = token(client.get("/ventas/nueva").text)
    duplicate = client.post("/ventas/nueva", data={"csrf":csrf,"producto_id":["2","2"],"cantidad":["1","1"]})
    assert "No repitás" in duplicate.text
    assert client.post("/ventas/nueva", data={"csrf":"falso","producto_id":["2"],"cantidad":["1"]}).status_code == 403
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM venta").fetchone()[0] == 1
        assert conn.execute("SELECT cantidad FROM existencia WHERE id_producto=2").fetchone()[0] == 2
    second = client.post("/ventas/nueva", data={"csrf":csrf,"producto_id":["2"],"cantidad":["2"]}, follow_redirects=False)
    assert second.status_code == 303
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM venta").fetchone()[0] == 2
        assert conn.execute("SELECT cantidad FROM existencia WHERE id_producto=2").fetchone()[0] == 0
    wrong = client.post("/ventas/nueva", data={"csrf":csrf,"producto_id":["2"],"cantidad":["1"]})
    assert "Existencias insuficientes" in wrong.text
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM venta").fetchone()[0] == 2
    unauth = TestClient(app)
    assert unauth.get("/ventas", follow_redirects=False).status_code == 303
    assert unauth.get("/clientes", follow_redirects=False).status_code == 303


def test_atomic_multi_item_transaction(monkeypatch,tmp_path):
    monkeypatch.setenv("LASPALMAS_DB",str(tmp_path/"atomic.sqlite3"))
    bootstrap_admin()
    client = TestClient(app)
    prepare(client)
    csrf = token(client.get("/ventas/nueva").text)
    attempt = client.post("/ventas/nueva", data={"csrf":csrf,"producto_id":["1","2"],"cantidad":["1","3"]})
    assert "Existencias insuficientes" in attempt.text
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM venta").fetchone()[0] == 0
        assert [r[0] for r in conn.execute("SELECT cantidad FROM existencia ORDER BY id_producto")] == [1,2]
    good = client.post("/ventas/nueva", data={"csrf":csrf,"producto_id":["1","2"],"cantidad":["1","2"]},follow_redirects=False)
    assert good.status_code == 303
    with connect() as conn:
        assert conn.execute("SELECT total FROM venta").fetchone()[0] == 990
        assert conn.execute("SELECT COUNT(*) FROM movimiento_inventario WHERE tipo='SALIDA'").fetchone()[0] == 2
        assert [r[0] for r in conn.execute("SELECT cantidad FROM existencia ORDER BY id_producto")] == [0,0]
