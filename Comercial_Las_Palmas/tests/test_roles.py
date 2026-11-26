import re
import pytest
from fastapi.testclient import TestClient
from app.core import bootstrap_admin, connect, hash_password
from app.main import app

READS = {
    "/panel": {1,2,3,4,5}, "/productos": {1,2,3,4,5},
    "/inventario": {1,2,3,4,5}, "/catalogos": {1},
    "/proveedores": {1,2}, "/compras": {1,2,3,5},
    "/compras/1": {1,2,3,5}, "/compras/nueva": {1,2},
    "/clientes": {1,4}, "/clientes/1/historial": {1,4},
    "/ventas": {1,4,5}, "/ventas/1": {1,4,5},
    "/ventas/nueva": {1,4}, "/productos/nuevo": {1},
    "/productos/1/editar": {1},
}
POSTS = {
    "/productos/nuevo": ({1}, dict(codigo="P2", nombre="Nuevo", precio_venta="5", id_categoria=1, id_marca=1)),
    "/productos/1/editar": ({1}, dict(codigo="P1", nombre="Editado", precio_venta="5", id_categoria=1, id_marca=1)),
    "/productos/1/estado": ({1}, {}),
    "/catalogos": ({1}, dict(tipo="marca", nombre="Otra")),
    "/proveedores": ({1,2}, dict(nombre="Otro proveedor")),
    "/compras/nueva": ({1,2}, dict(id_proveedor=1, producto_id=[1], cantidad=[1], costo_unitario=["2"])),
    "/compras/1/recibir": ({1,3}, {}),
    "/clientes": ({1,4}, dict(nombre="Otro cliente")),
    "/ventas/nueva": ({1,4}, dict(producto_id=[1], cantidad=[1])),
}

@pytest.fixture
def setup(monkeypatch, tmp_path):
    monkeypatch.setenv("LASPALMAS_DB", str(tmp_path/"roles.sqlite3"))
    bootstrap_admin()
    with connect() as db:
        for role in range(2,6):
            db.execute("INSERT INTO usuario(id_rol,nombre,usuario,clave) VALUES (?,?,?,?)",
                       (role, f"Rol {role}", f"rol{role}", hash_password("prueba")))
        db.execute("INSERT INTO categoria(nombre) VALUES ('General')")
        db.execute("INSERT INTO marca(nombre) VALUES ('General')")
        db.execute("INSERT INTO producto(codigo,nombre,precio_venta,id_categoria,id_marca) VALUES ('P1','Producto',5,1,1)")
        db.execute("INSERT INTO existencia VALUES (1,10)")
        db.execute("INSERT INTO proveedor(nombre) VALUES ('Proveedor')")
        db.execute("INSERT INTO cliente(nombre) VALUES ('Cliente')")
        db.execute("INSERT INTO compra(id_proveedor,id_usuario) VALUES (1,1)")
        db.execute("INSERT INTO detalle_compra(id_compra,id_producto,cantidad,costo_unitario) VALUES (1,1,1,2)")
        db.execute("INSERT INTO venta(id_cliente,id_vendedor,total) VALUES (1,1,5)")
        db.execute("INSERT INTO detalle_venta(id_venta,id_producto,cantidad,precio_unitario) VALUES (1,1,1,5)")


def login(role):
    client = TestClient(app)
    csrf = re.search(r'name="csrf" value="([^"]+)"', client.get("/ingresar").text).group(1)
    assert client.post("/ingresar", data=dict(csrf=csrf, usuario="admin" if role==1 else f"rol{role}",
                                            clave="admin" if role==1 else "prueba"), follow_redirects=False).status_code == 303
    return client

@pytest.mark.parametrize("role", range(1,6))
def test_read_matrix_and_menu(setup, role):
    with login(role) as client:
        menu = client.get("/panel").text
        for path, roles in READS.items():
            response=client.get(path, follow_redirects=False)
            assert response.status_code == (200 if role in roles else 403), (role,path)
            if path.count("/")==1:
                assert (f'href="{path}"' in menu) == (role in roles), (role,path)
        purchases=client.get("/compras").text
        assert ('href="/compras/nueva"' in purchases) == (role in {1,2})
        assert ('action="/compras/1/recibir"' in client.get("/compras/1").text) == (role in {1,3})
        assert ('href="/ventas/nueva"' in client.get("/ventas").text) == (role in {1,4})

@pytest.mark.parametrize("role", range(1,6))
@pytest.mark.parametrize("path", POSTS)
def test_write_matrix(setup, role, path):
    roles, payload=POSTS[path]
    with login(role) as client:
        csrf=re.search(r'name="csrf" value="([^"]+)"', client.get("/panel").text).group(1)
        with connect() as db:
            before=list(db.iterdump())
        response=client.post(path,data={**payload,"csrf":csrf},follow_redirects=False)
        assert response.status_code == (303 if role in roles else 403), (role,path,response.text)
        if role not in roles:
            with connect() as db:
                assert list(db.iterdump()) == before


def test_anonymous_and_disabled_account(setup):
    with TestClient(app) as client:
        for path in READS:
            assert client.get(path,follow_redirects=False).status_code==303
        for path, (_, payload) in POSTS.items():
            assert client.post(path,data={**payload,"csrf":"fake"},follow_redirects=False).status_code==303
    with login(4) as client:
        with connect() as db:
            db.execute("UPDATE usuario SET activo=0 WHERE id_rol=4")
        assert client.get("/ventas",follow_redirects=False).status_code==303


def test_create_role_account_preserves_duplicates(monkeypatch, tmp_path):
    import crear_usuario
    monkeypatch.setenv("LASPALMAS_DB", str(tmp_path/"accounts.sqlite3"))
    monkeypatch.setattr("sys.argv", ["crear_usuario.py", "--usuario", "bodega", "--nombre", "Bodega", "--rol", "3"])
    monkeypatch.setattr(crear_usuario.getpass, "getpass", lambda prompt: "clave-prueba")
    crear_usuario.main()
    from app.core import verify_password
    with connect() as db:
        row = db.execute("SELECT id_rol,clave FROM usuario WHERE usuario='bodega'").fetchone()
        assert row[0] == 3 and verify_password("clave-prueba", row[1])
        before = list(db.iterdump())
    with pytest.raises(SystemExit):
        crear_usuario.main()
    with connect() as db:
        assert list(db.iterdump()) == before
