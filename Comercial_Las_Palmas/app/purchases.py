from __future__ import annotations

import sqlite3
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse

from .core import connect
from .main import check_csrf, current_user, redirect, render

router = APIRouter()


def require_role(request: Request, *role_ids: int):
    user = current_user(request)
    if user is None:
        return None
    if user["id_rol"] not in role_ids:
        raise HTTPException(403, "No tenés permiso para realizar esta operación")
    return user


def validate_money(value: str):
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError):
        raise ValueError("Ingresá un costo válido")
    if not amount.is_finite() or amount < 0 or amount > 99999999 or amount.as_tuple().exponent < -2:
        raise ValueError("El costo debe ser positivo o cero y tener como máximo dos decimales")
    return str(amount.quantize(Decimal("0.01")))


@router.get("/proveedores", response_class=HTMLResponse)
def suppliers(request: Request):
    if not require_role(request, 1, 2):
        return redirect("/ingresar")
    with connect() as conn:
        rows = conn.execute("SELECT * FROM proveedor ORDER BY id_proveedor DESC").fetchall()
    return render(request, "suppliers.html", proveedores=rows)


@router.post("/proveedores")
def add_supplier(request: Request, csrf: str = Form(...), nombre: str = Form(...), telefono: str = Form(""), correo: str = Form("")):
    if not require_role(request, 1, 2):
        return redirect("/ingresar")
    check_csrf(request, csrf)
    name, phone, email = nombre.strip(), telefono.strip(), correo.strip()
    if not name or len(name) > 120 or len(phone) > 40 or len(email) > 160 or (email and ("@" not in email or " " in email)):
        return redirect("/proveedores?error=Revis%C3%A1%20los%20datos%20del%20proveedor")
    with connect() as conn:
        found = conn.execute("SELECT 1 FROM proveedor WHERE lower(nombre)=lower(?)", (name,)).fetchone()
        if found:
            return redirect("/proveedores?error=Ya%20existe%20un%20proveedor%20con%20ese%20nombre")
        conn.execute("INSERT INTO proveedor(nombre,telefono,correo) VALUES (?,?,?)", (name, phone, email))
    return redirect("/proveedores?aviso=Proveedor%20registrado")


@router.get("/compras", response_class=HTMLResponse)
def purchases(request: Request):
    if not require_role(request, 1, 2, 3):
        return redirect("/ingresar")
    with connect() as conn:
        rows = conn.execute(
            "SELECT c.id_compra,c.fecha,c.estado,p.nombre proveedor,u.nombre responsable,"
            "COUNT(d.id_detalle_compra) lineas,COALESCE(SUM(d.cantidad*d.costo_unitario),0) total "
            "FROM compra c JOIN proveedor p USING(id_proveedor) "
            "JOIN usuario u ON u.id_usuario=c.id_usuario "
            "LEFT JOIN detalle_compra d USING(id_compra) "
            "GROUP BY c.id_compra ORDER BY c.id_compra DESC"
        ).fetchall()
    return render(request, "purchases.html", compras=rows)


def purchase_form(request: Request, error=None, values=None, lines=None):
    with connect() as conn:
        suppliers_list = conn.execute("SELECT id_proveedor,nombre FROM proveedor ORDER BY nombre").fetchall()
        products_list = conn.execute("SELECT id_producto,codigo,nombre FROM producto WHERE activo=1 ORDER BY nombre").fetchall()
    return render(request, "purchase_form.html", error=error, proveedores=suppliers_list,
                  productos=products_list, values=values or {},
                  lineas=lines or [{"id_producto": "", "cantidad": 1, "costo_unitario": ""}])


@router.get("/compras/nueva", response_class=HTMLResponse)
def new_purchase_page(request: Request):
    if not require_role(request, 1, 2):
        return redirect("/ingresar")
    return purchase_form(request)


@router.post("/compras/nueva")
def register_purchase(request: Request, csrf: str = Form(...), id_proveedor: int = Form(...),
                      producto_id: list[int] = Form(...), cantidad: list[int] = Form(...),
                      costo_unitario: list[str] = Form(...)):
    user = require_role(request, 1, 2)
    if not user:
        return redirect("/ingresar")
    check_csrf(request, csrf)
    values = {"id_proveedor": id_proveedor}
    lines = [{"id_producto": p, "cantidad": q, "costo_unitario": c}
             for p, q, c in zip(producto_id, cantidad, costo_unitario)]
    try:
        if not producto_id or len(producto_id) != len(cantidad) or len(producto_id) != len(costo_unitario) or len(producto_id) > 40:
            raise ValueError("Agregá entre uno y cuarenta productos a la compra")
        if len(set(producto_id)) != len(producto_id):
            raise ValueError("No repitás un producto dentro de la misma compra")
        prepared = []
        for pid, qty, cost in zip(producto_id, cantidad, costo_unitario):
            if qty <= 0 or qty > 1000000:
                raise ValueError("La cantidad debe ser mayor que cero")
            prepared.append((pid, qty, validate_money(cost)))
        with connect() as conn:
            if not conn.execute("SELECT 1 FROM proveedor WHERE id_proveedor=?", (id_proveedor,)).fetchone():
                raise ValueError("Seleccioná un proveedor válido")
            placeholders = ",".join("?" for _ in producto_id)
            valid = conn.execute(f"SELECT COUNT(*) FROM producto WHERE activo=1 AND id_producto IN ({placeholders})", producto_id).fetchone()[0]
            if valid != len(producto_id):
                raise ValueError("Seleccioná únicamente productos activos")
            cursor = conn.execute("INSERT INTO compra(id_proveedor,id_usuario) VALUES (?,?)", (id_proveedor, user["id_usuario"]))
            purchase_id = cursor.lastrowid
            conn.executemany(
                "INSERT INTO detalle_compra(id_compra,id_producto,cantidad,costo_unitario) VALUES (?,?,?,?)",
                [(purchase_id, pid, qty, cost) for pid, qty, cost in prepared]
            )
            conn.executemany("INSERT OR IGNORE INTO producto_proveedor(id_producto,id_proveedor) VALUES (?,?)",
                             [(pid, id_proveedor) for pid in producto_id])
    except (ValueError, sqlite3.IntegrityError) as exc:
        message = str(exc) if isinstance(exc, ValueError) else "No se pudo registrar la compra. Revisá los datos"
        return purchase_form(request, error=message, values=values, lines=lines)
    return redirect(f"/compras/{purchase_id}?aviso=Compra%20registrada")


@router.get("/compras/{purchase_id}", response_class=HTMLResponse)
def purchase_details(request: Request, purchase_id: int):
    if not require_role(request, 1, 2, 3):
        return redirect("/ingresar")
    with connect() as conn:
        item = conn.execute(
            "SELECT c.*,p.nombre proveedor,u.nombre responsable FROM compra c "
            "JOIN proveedor p USING(id_proveedor) JOIN usuario u ON u.id_usuario=c.id_usuario "
            "WHERE c.id_compra=?", (purchase_id,)
        ).fetchone()
        if item is None:
            raise HTTPException(404, "Compra no encontrada")
        lines = conn.execute(
            "SELECT d.*,p.codigo,p.nombre FROM detalle_compra d JOIN producto p USING(id_producto) "
            "WHERE d.id_compra=? ORDER BY d.id_detalle_compra", (purchase_id,)
        ).fetchall()
        receipt = conn.execute("SELECT r.*,u.nombre responsable FROM recepcion r "
                               "JOIN usuario u ON u.id_usuario=r.id_usuario WHERE id_compra=?",
                               (purchase_id,)).fetchone()
        total = sum(Decimal(str(line["cantidad"])) * Decimal(str(line["costo_unitario"])) for line in lines)
    return render(request, "purchase_detail.html", compra=item, lineas=lines, recepcion=receipt,
                  total=total, puede_recibir=current_user(request)["id_rol"] in (1, 3))


@router.post("/compras/{purchase_id}/recibir")
def receive_purchase(request: Request, purchase_id: int, csrf: str = Form(...)):
    user = require_role(request, 1, 3)
    if not user:
        return redirect("/ingresar")
    check_csrf(request, csrf)
    try:
        with connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            purchase = conn.execute("SELECT estado FROM compra WHERE id_compra=?", (purchase_id,)).fetchone()
            if purchase is None:
                raise HTTPException(404, "Compra no encontrada")
            if purchase["estado"] != "REGISTRADA":
                return redirect(f"/compras/{purchase_id}?error=Esta%20compra%20ya%20fue%20recibida")
            lines = conn.execute("SELECT id_producto,cantidad FROM detalle_compra WHERE id_compra=?", (purchase_id,)).fetchall()
            if not lines:
                raise ValueError("La compra no tiene productos para recibir")
            cursor = conn.execute("INSERT INTO recepcion(id_compra,id_usuario,confirmada) VALUES (?,?,1)",
                                  (purchase_id, user["id_usuario"]))
            receipt_id = cursor.lastrowid
            for line in lines:
                conn.execute("INSERT OR IGNORE INTO existencia(id_producto,cantidad) VALUES (?,0)", (line["id_producto"],))
                conn.execute("UPDATE existencia SET cantidad=cantidad+? WHERE id_producto=?",
                             (line["cantidad"], line["id_producto"]))
                conn.execute("INSERT INTO movimiento_inventario(id_producto,id_usuario,tipo,cantidad,motivo,id_recepcion) "
                             "VALUES (?,?,'ENTRADA',?,?,?)",
                             (line["id_producto"], user["id_usuario"], line["cantidad"],
                              "Recepción de compra", receipt_id))
            updated = conn.execute("UPDATE compra SET estado='RECIBIDA' WHERE id_compra=? AND estado='REGISTRADA'", (purchase_id,))
            if updated.rowcount != 1:
                raise ValueError("No se pudo confirmar la recepción")
    except (ValueError, sqlite3.IntegrityError) as exc:
        message = "No se pudo confirmar la recepción" if isinstance(exc, sqlite3.IntegrityError) else str(exc)
        from urllib.parse import quote
        return redirect(f"/compras/{purchase_id}?error={quote(message)}")
    return redirect(f"/compras/{purchase_id}?aviso=Recepci%C3%B3n%20confirmada")
