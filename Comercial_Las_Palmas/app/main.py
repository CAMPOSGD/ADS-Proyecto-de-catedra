
from __future__ import annotations

import os
import secrets
import sqlite3
from contextlib import asynccontextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlencode

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from .core import authenticate, bootstrap_admin, connect, session_secret

DIR = Path(__file__).resolve().parent
@asynccontextmanager
async def lifespan(app):
    bootstrap_admin()
    yield


app = FastAPI(title="Comercial Las Palmas", docs_url=None, redoc_url=None, lifespan=lifespan)
secret = session_secret()
app.add_middleware(SessionMiddleware, secret_key=secret, same_site="lax", https_only=False)
app.mount("/static", StaticFiles(directory=DIR / "static"), name="static")
templates = Jinja2Templates(directory=DIR / "templates")


def redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)

def current_user(request: Request):
    uid = request.session.get("usuario_id")
    if not isinstance(uid, int):
        return None
    with connect() as conn:
        return conn.execute(
            "SELECT u.id_usuario, u.nombre, u.usuario, u.id_rol, r.nombre AS rol "
            "FROM usuario u JOIN rol r ON r.id_rol = u.id_rol "
            "WHERE u.id_usuario = ? AND u.activo = 1",
            (uid,)
        ).fetchone()



def csrf_token(request: Request) -> str:
    if not request.session.get("csrf"):
        request.session["csrf"] = secrets.token_urlsafe(32)
    return request.session["csrf"]


def check_csrf(request: Request, token: str):
    old = request.session.get("csrf")
    if not old or not secrets.compare_digest(old, token):
        raise HTTPException(403, "Solicitud inválida")


def render(request: Request, name: str, **data):
    return templates.TemplateResponse(request=request, name=name,
                                      context={"usuario": current_user(request), "csrf": csrf_token(request), **data})


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    if exc.status_code == 403:
        response = render(request, "forbidden.html")
        response.status_code = 403
        return response
    from fastapi.exception_handlers import http_exception_handler
    return await http_exception_handler(request, exc)


def require_auth(request: Request):
    return current_user(request)


def require_role(request: Request, *role_ids: int):
    user = current_user(request)
    if not user:
        return None
    if user["id_rol"] not in role_ids:
        raise HTTPException(403, "Sin permisos")
    return user


def require_admin(request: Request):
    return require_role(request, 1)


@app.get("/")
def home(request: Request):
    return redirect("/panel" if current_user(request) else "/ingresar")


@app.get("/ingresar", response_class=HTMLResponse)
def login_get(request: Request):
    if current_user(request):
        return redirect("/panel")
    return render(request, "login.html", error=None)



@app.post("/ingresar")
def login_post(request: Request, usuario: str = Form(...), clave: str = Form(...), csrf: str = Form(...)):
    check_csrf(request, csrf)

    user_id = authenticate(usuario, clave)
    if user_id is None:
        return render(request, "login.html", error="Credenciales incorrectas")

    request.session.clear()
    request.session["usuario_id"] = user_id

    return redirect("/panel")



@app.post("/salir")
def logout(request: Request, csrf: str = Form(...)):
    check_csrf(request, csrf)
    request.session.clear()
    return redirect("/ingresar")


@app.get("/panel", response_class=HTMLResponse)
def dashboard(request: Request):
    if not require_auth(request):
        return redirect("/ingresar")
    with connect() as conn:
        stats = conn.execute("SELECT (SELECT count(*) FROM producto WHERE activo=1) productos, "
                             "(SELECT coalesce(sum(cantidad),0) FROM existencia) unidades, "
                             "(SELECT count(*) FROM producto p JOIN existencia e USING(id_producto) "
                             " WHERE p.activo=1 AND e.cantidad <= p.existencia_minima) alertas").fetchone()
    return render(request, "dashboard.html", stats=stats)


@app.get("/productos", response_class=HTMLResponse)
def products(request: Request, q: str = ""):
    if not require_auth(request):
        return redirect("/ingresar")
    with connect() as conn:
        rows = conn.execute("SELECT p.*, c.nombre categoria, m.nombre marca, e.cantidad stock "
                            "FROM producto p JOIN categoria c USING(id_categoria) "
                            "JOIN marca m USING(id_marca) LEFT JOIN existencia e USING(id_producto) "
                            "WHERE p.codigo LIKE ? OR p.nombre LIKE ? OR p.modelo LIKE ? "
                            "ORDER BY p.id_producto DESC", (f"%{q}%",)*3).fetchall()
    return render(request, "products.html", productos=rows, q=q)


@app.get("/productos/nuevo", response_class=HTMLResponse)
def new_product_form(request: Request):
    if not require_admin(request):
        return redirect("/ingresar")
    return product_form(request)


def product_form(request: Request, error=None, values=None, producto=None):
    with connect() as conn:
        cats = conn.execute("SELECT * FROM categoria ORDER BY nombre").fetchall()
        brands = conn.execute("SELECT * FROM marca ORDER BY nombre").fetchall()
    return render(request, "product_form.html", categorias=cats, marcas=brands, error=error,
                  values=values or {}, producto=producto)


def validate_product(codigo, nombre, modelo, precio_venta, id_categoria, id_marca, existencia_minima):
    if not codigo.strip() or not nombre.strip() or len(codigo) > 40 or len(nombre) > 120:
        raise ValueError("Código y nombre son obligatorios (máximo 40 y 120 caracteres).")
    try:
        precio = Decimal(precio_venta)
    except InvalidOperation:
        raise ValueError("El precio debe ser un número.")
    if not precio.is_finite() or precio < 0 or precio > 99999999 or precio.as_tuple().exponent < -2:
        raise ValueError("El precio debe ser válido, no negativo y tener máximo dos decimales.")
    if existencia_minima < 0:
        raise ValueError("La existencia mínima no puede ser negativa.")
    return (codigo.strip(), nombre.strip(), modelo.strip(), str(precio), id_categoria, id_marca, existencia_minima)


@app.post("/productos/nuevo")
def new_product(request: Request, csrf: str = Form(...), codigo: str = Form(...), nombre: str = Form(...),
                modelo: str = Form(""), precio_venta: str = Form(...), id_categoria: int = Form(...),
                id_marca: int = Form(...), existencia_minima: int = Form(0)):
    if not require_admin(request):
        return redirect("/ingresar")
    check_csrf(request, csrf)
    values = locals().copy()
    try:
        params = validate_product(codigo, nombre, modelo, precio_venta, id_categoria, id_marca, existencia_minima)
        with connect() as conn:
            cursor = conn.execute("INSERT INTO producto (codigo,nombre,modelo,precio_venta,id_categoria,id_marca,existencia_minima) "
                                  "VALUES (?,?,?,?,?,?,?)", params)
            conn.execute("INSERT INTO existencia(id_producto,cantidad) VALUES (?,0)", (cursor.lastrowid,))
    except sqlite3.IntegrityError as exc:
        message = ("Ya existe un producto con ese código." if "producto.codigo" in str(exc)
                   else "Seleccioná una categoría y una marca válidas.")
        return product_form(request, error=message, values=values)
    except ValueError as exc:
        return product_form(request, error=str(exc), values=values)
    return redirect("/productos?" + urlencode({"aviso": "Producto guardado"}))


@app.get("/productos/{pid}/editar", response_class=HTMLResponse)
def edit_product_form(request: Request, pid: int):
    if not require_admin(request):
        return redirect("/ingresar")
    with connect() as conn:
        p = conn.execute("SELECT * FROM producto WHERE id_producto=?", (pid,)).fetchone()
    if p is None:
        raise HTTPException(404, "Producto no encontrado")
    return product_form(request, values=dict(p), producto=p)


@app.post("/productos/{pid}/editar")
def edit_product(request: Request, pid: int, csrf: str = Form(...), codigo: str = Form(...),
                 nombre: str = Form(...), modelo: str = Form(""), precio_venta: str = Form(...),
                 id_categoria: int = Form(...), id_marca: int = Form(...), existencia_minima: int = Form(0)):
    if not require_admin(request):
        return redirect("/ingresar")
    check_csrf(request, csrf)
    values = locals().copy()
    with connect() as conn:
        producto = conn.execute("SELECT * FROM producto WHERE id_producto=?", (pid,)).fetchone()
    if producto is None:
        raise HTTPException(404, "Producto no encontrado")
    try:
        params = validate_product(codigo, nombre, modelo, precio_venta, id_categoria, id_marca, existencia_minima)
        with connect() as conn:
            result = conn.execute("UPDATE producto SET codigo=?,nombre=?,modelo=?,precio_venta=?,id_categoria=?,id_marca=?,existencia_minima=? "
                                  "WHERE id_producto=?", (*params, pid))
            if result.rowcount != 1:
                raise ValueError("Producto no encontrado")
    except sqlite3.IntegrityError as exc:
        if "producto.codigo" in str(exc):
            mensaje = f"Ya existe un producto registrado con el código {codigo}."
        else:
            mensaje = "No se pudo guardar el producto. Revisá la información ingresada."
        return product_form(request, error=mensaje, values=values, producto=producto)
    except ValueError as exc:
        return product_form(request, error=str(exc), values=values, producto=producto)
    return redirect("/productos?" + urlencode({"aviso": "Producto actualizado"}))


@app.post("/productos/{pid}/estado")
def toggle_product(request: Request, pid: int, csrf: str = Form(...)):
    if not require_admin(request):
        return redirect("/ingresar")
    check_csrf(request, csrf)
    with connect() as conn:
        conn.execute("UPDATE producto SET activo=1-activo WHERE id_producto=?", (pid,))
    return redirect("/productos")


@app.get("/inventario", response_class=HTMLResponse)
def stock(request: Request):
    if not require_auth(request):
        return redirect("/ingresar")
    with connect() as conn:
        rows = conn.execute("SELECT p.codigo,p.nombre,p.modelo,p.existencia_minima,e.cantidad "
                            "FROM producto p JOIN existencia e USING(id_producto) WHERE p.activo=1 "
                            "ORDER BY p.nombre").fetchall()
    return render(request, "stock.html", productos=rows)


@app.get("/catalogos", response_class=HTMLResponse)
def catalogs(request: Request):
    if not require_admin(request):
        return redirect("/ingresar")
    with connect() as conn:
        cats = conn.execute("SELECT * FROM categoria ORDER BY nombre").fetchall()
        brands = conn.execute("SELECT * FROM marca ORDER BY nombre").fetchall()
    return render(request, "catalogs.html", categorias=cats, marcas=brands)


@app.post("/catalogos")
def add_catalog(request: Request, csrf: str = Form(...), tipo: str = Form(...), nombre: str = Form(...)):
    if not require_admin(request):
        return redirect("/ingresar")
    check_csrf(request, csrf)
    if tipo not in {"categoria", "marca"}:
        raise HTTPException(400, "Catálogo inválido")
    nombre = nombre.strip()
    if not nombre or len(nombre) > 80:
        return redirect("/catalogos?error=" + "Nombre%20inv%C3%A1lido")
    with connect() as conn:
        try:
            conn.execute(f"INSERT INTO {tipo}(nombre) VALUES (?)", (nombre,))
        except sqlite3.IntegrityError:
            return redirect("/catalogos?error=" + "Registro%20duplicado")
    return redirect("/catalogos")


@app.get("/salud")
def health():
    try:
        with connect() as conn:
            conn.execute("SELECT 1").fetchone()
        return {"estado": "ok", "base_datos": "conectada"}
    except sqlite3.Error:
        raise HTTPException(503, "Base de datos no disponible")

from .purchases import router as purchases_router
app.include_router(purchases_router)

from .sales import router as sales_router
app.include_router(sales_router)
