from __future__ import annotations

import os
import re
import sqlite3

os.environ["LASPALMAS_SESSION_SECRET"] = "key-for-tests-only-xxxxxxxxxxxxxxxxxx"

from fastapi.testclient import TestClient
from app.core import bootstrap_admin, connect
from app.main import app


def token(body):
    return re.search(r'name="csrf" value="([^"]+)"', body).group(1)


def test_purchase_workflow(monkeypatch, tmp_path):
    monkeypatch.setenv("LASPALMAS_DB", str(tmp_path / "datos.sqlite3"))
    bootstrap_admin()
    client = TestClient(app)
    csrf = token(client.get("/ingresar").text)
    assert client.post("/ingresar", data={"usuario": "admin", "clave": "admin", "csrf": csrf}, follow_redirects=False).status_code == 303
    with connect() as conn:
        conn.execute("INSERT INTO categoria(nombre) VALUES ('Refrigeradoras')")
        conn.execute("INSERT INTO marca(nombre) VALUES ('Samsung')")
        conn.execute("INSERT INTO producto(codigo,nombre,id_categoria,id_marca,precio_venta,existencia_minima) VALUES ('REF-001','Refrigeradora gris',1,1,850,3)")
        conn.execute("INSERT INTO producto(codigo,nombre,id_categoria,id_marca,precio_venta,existencia_minima) VALUES ('REF-002','Refrigeradora azul',1,1,750,3)")
        conn.execute("INSERT INTO existencia(id_producto,cantidad) VALUES (1,0)")
        conn.execute("INSERT INTO existencia(id_producto,cantidad) VALUES (2,0)")
    assert client.get("/proveedores").status_code == 200
    csrf = token(client.get("/proveedores").text)
    assert client.post("/proveedores", data={"nombre":"Distribuidora Uno","telefono":"2222-2222","csrf":csrf}, follow_redirects=False).status_code == 303
    r = client.post("/proveedores", data={"nombre":"distribuidora uno","csrf":csrf}, follow_redirects=False)
    assert "Ya%20existe" in r.headers["location"]
    r = client.get("/compras/nueva")
    assert r.status_code == 200
    csrf = token(r.text)
    purchase = {"csrf":csrf,"id_proveedor":"1","producto_id":["1","2"],"cantidad":["5","3"],"costo_unitario":["300.50","200.00"]}
    r = client.post("/compras/nueva", data=purchase, follow_redirects=False)
    assert r.status_code == 303, r.text[:400]
    assert "/compras/1" in r.headers["location"]
    with connect() as conn:
        assert conn.execute("SELECT estado FROM compra WHERE id_compra=1").fetchone()[0] == "REGISTRADA"
        assert [x[0] for x in conn.execute("SELECT cantidad FROM existencia ORDER BY id_producto")] == [0,0]
        assert conn.execute("SELECT COUNT(*) FROM detalle_compra").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM producto_proveedor").fetchone()[0] == 2
    assert "Pendiente de recepción" in client.get("/compras/1").text
    csrf = token(client.get("/compras/1").text)
    r = client.post("/compras/1/recibir", data={"csrf":csrf}, follow_redirects=False)
    assert r.status_code == 303
    with connect() as conn:
        assert [x[0] for x in conn.execute("SELECT cantidad FROM existencia ORDER BY id_producto")] == [5,3]
        assert conn.execute("SELECT COUNT(*) FROM recepcion").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM movimiento_inventario WHERE tipo='ENTRADA'").fetchone()[0] == 2
        assert conn.execute("SELECT estado FROM compra").fetchone()[0] == "RECIBIDA"
    r = client.post("/compras/1/recibir", data={"csrf":csrf}, follow_redirects=False)
    assert r.status_code == 303
    with connect() as conn:
        assert [x[0] for x in conn.execute("SELECT cantidad FROM existencia ORDER BY id_producto")] == [5,3]
        assert conn.execute("SELECT COUNT(*) FROM recepcion").fetchone()[0] == 1
    r = client.post("/compras/nueva", data={**purchase,"costo_unitario":["-1","200"]}, follow_redirects=False)
    assert r.status_code == 200
    assert "El costo debe" in r.text
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM compra").fetchone()[0] == 1
    assert client.post("/compras/nueva", data={**purchase,"csrf":"mala"}).status_code == 403
    anon = TestClient(app)
    assert anon.get("/compras", follow_redirects=False).status_code == 303
    assert anon.get("/proveedores", follow_redirects=False).status_code == 303
