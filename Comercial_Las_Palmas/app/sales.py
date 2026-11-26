from __future__ import annotations

import sqlite3
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from urllib.parse import quote

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse

from .core import connect
from .main import check_csrf, current_user, redirect, render

router = APIRouter()
CENT = Decimal("0.01")


def require_sales_role(request: Request):
    user = current_user(request)
    if user is None:
        return None
    if user["id_rol"] not in (1, 4):
        raise HTTPException(403, "No tenés permiso para registrar ventas")
    return user


def money(value: object) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("El producto tiene un precio de venta inválido")
    if not result.is_finite() or result < 0 or result > 99999999:
        raise ValueError("El producto tiene un precio de venta inválido")
    return result.quantize(CENT, rounding=ROUND_HALF_UP)


@router.get("/clientes", response_class=HTMLResponse)
def customers(request: Request):
    if not require_sales_role(request):
        return redirect("/ingresar")
    with connect() as conn:
        rows = conn.execute(
            "SELECT c.*, COUNT(v.id_venta) AS ventas, COALESCE(SUM(v.total),0) AS total "
            "FROM cliente c LEFT JOIN venta v ON v.id_cliente=c.id_cliente "
            "GROUP BY c.id_cliente ORDER BY c.id_cliente DESC"
        ).fetchall()
    return render(request, "customers.html", clientes=rows)


@router.post("/clientes")
def add_customer(request: Request, csrf: str = Form(...), nombre: str = Form(...),
                 telefono: str = Form(""), correo: str = Form("")):
    if not require_sales_role(request):
        return redirect("/ingresar")
    check_csrf(request, csrf)
    nombre, telefono, correo = nombre.strip(), telefono.strip(), correo.strip()
    if not nombre or len(nombre) > 120 or len(telefono) > 40 or len(correo) > 160:
        return redirect("/clientes?error=" + quote("Revisá los datos del cliente"))
    if correo and ("@" not in correo or " " in correo):
        return redirect("/clientes?error=" + quote("Ingresá un correo electrónico válido"))
    with connect() as conn:
        conn.execute("INSERT INTO cliente(nombre,telefono,correo) VALUES (?,?,?)", (nombre, telefono, correo))
    return redirect("/clientes?aviso=" + quote("Cliente registrado"))


@router.get("/clientes/{customer_id}/historial", response_class=HTMLResponse)
def customer_history(request: Request, customer_id: int):
    if not require_sales_role(request):
        return redirect("/ingresar")
    with connect() as conn:
        customer = conn.execute("SELECT * FROM cliente WHERE id_cliente=?", (customer_id,)).fetchone()
        if customer is None:
            raise HTTPException(404, "Cliente no encontrado")
        sales = conn.execute(
            "SELECT v.id_venta,v.fecha,v.total,u.nombre vendedor FROM venta v "
            "JOIN usuario u ON u.id_usuario=v.id_vendedor "
            "WHERE v.id_cliente=? ORDER BY v.id_venta DESC", (customer_id,)
        ).fetchall()
    return render(request, "customer_history.html", cliente=customer, ventas=sales)


@router.get("/ventas", response_class=HTMLResponse)
def sales(request: Request):
    if current_user(request) is None:
        return redirect("/ingresar")
    with connect() as conn:
        rows = conn.execute(
            "SELECT v.id_venta,v.fecha,v.total,c.nombre cliente,u.nombre vendedor "
            "FROM venta v LEFT JOIN cliente c USING(id_cliente) "
            "JOIN usuario u ON u.id_usuario=v.id_vendedor "
            "ORDER BY v.id_venta DESC"
        ).fetchall()
    return render(request, "sales.html", ventas=rows)


def show_sale_form(request: Request, error=None, values=None, lines=None):
    with connect() as conn:
        customers_list = conn.execute("SELECT id_cliente,nombre FROM cliente ORDER BY nombre").fetchall()
        products_list = conn.execute(
            "SELECT p.id_producto,p.codigo,p.nombre,p.modelo,p.precio_venta,"
            "COALESCE(e.cantidad,0) stock FROM producto p "
            "LEFT JOIN existencia e ON e.id_producto=p.id_producto "
            "WHERE p.activo=1 ORDER BY p.nombre"
        ).fetchall()
    return render(request, "sale_form.html", clientes=customers_list, productos=products_list,
                  error=error, values=values or {},
                  lineas=lines or [{"id_producto": "", "cantidad": 1}])


@router.get("/ventas/nueva", response_class=HTMLResponse)
def new_sale_page(request: Request):
    if not require_sales_role(request):
        return redirect("/ingresar")
    return show_sale_form(request)


@router.post("/ventas/nueva")
def register_sale(request: Request, csrf: str = Form(...), cliente_id: str = Form(""),
                  producto_id: list[int] = Form(...), cantidad: list[int] = Form(...)):
    user = require_sales_role(request)
    if user is None:
        return redirect("/ingresar")
    check_csrf(request, csrf)
    values = {"cliente_id": cliente_id}
    lines = [{"id_producto": pid, "cantidad": qty} for pid, qty in zip(producto_id, cantidad)]
    try:
        if not producto_id or len(producto_id) != len(cantidad) or len(producto_id) > 40:
            raise ValueError("Agregá entre uno y cuarenta productos a la venta")
        if len(set(producto_id)) != len(producto_id):
            raise ValueError("No repitás el mismo producto en una venta")
        if any(qty <= 0 or qty > 1000000 for qty in cantidad):
            raise ValueError("Las cantidades deben ser mayores que cero")
        if cliente_id:
            if not cliente_id.isdecimal() or int(cliente_id) <= 0:
                raise ValueError("Seleccioná un cliente válido")
            customer_id = int(cliente_id)
        else:
            customer_id = None
        with connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if customer_id is not None:
                exists = conn.execute("SELECT 1 FROM cliente WHERE id_cliente=?", (customer_id,)).fetchone()
                if not exists:
                    raise ValueError("El cliente seleccionado no existe")
            placeholders = ",".join("?" for _ in producto_id)
            products_list = conn.execute(
                "SELECT p.id_producto,p.codigo,p.nombre,p.precio_venta,p.activo,"
                "COALESCE(e.cantidad,0) stock FROM producto p "
                "LEFT JOIN existencia e ON e.id_producto=p.id_producto "
                f"WHERE p.id_producto IN ({placeholders})", producto_id
            ).fetchall()
            products = {item["id_producto"]: item for item in products_list}
            prepared = []
            total = Decimal("0.00")
            for pid, qty in zip(producto_id, cantidad):
                item = products.get(pid)
                if item is None or item["activo"] != 1:
                    raise ValueError("Hay productos inexistentes o inactivos en la venta")
                if item["stock"] < qty:
                    raise ValueError(
                        f"Existencias insuficientes para {item['codigo']} — {item['nombre']}. "
                        f"Disponibles: {item['stock']}; solicitadas: {qty}."
                    )
                price = money(item["precio_venta"])
                total += price * qty
                prepared.append((pid, qty, price))
            total = total.quantize(CENT)
            cursor = conn.execute(
                "INSERT INTO venta(id_cliente,id_vendedor,total,estado) VALUES (?,?,?,'CONFIRMADA')",
                (customer_id, user["id_usuario"], str(total))
            )
            sale_id = cursor.lastrowid
            for pid, qty, price in prepared:
                result = conn.execute(
                    "UPDATE existencia SET cantidad=cantidad-? "
                    "WHERE id_producto=? AND cantidad>=?", (qty, pid, qty)
                )
                if result.rowcount != 1:
                    raise ValueError("La disponibilidad cambió. Revisá las cantidades e intentá nuevamente")
                conn.execute(
                    "INSERT INTO detalle_venta(id_venta,id_producto,cantidad,precio_unitario) VALUES (?,?,?,?)",
                    (sale_id, pid, qty, str(price))
                )
                conn.execute(
                    "INSERT INTO movimiento_inventario(id_producto,id_usuario,tipo,cantidad,motivo,id_venta) "
                    "VALUES (?,?,'SALIDA',?,?,?)",
                    (pid, user["id_usuario"], qty, "Venta confirmada", sale_id)
                )
    except (ValueError, sqlite3.IntegrityError) as exc:
        message = str(exc) if isinstance(exc, ValueError) else "No se pudo registrar la venta. Revisá los datos ingresados"
        return show_sale_form(request, error=message, values=values, lines=lines)
    return redirect(f"/ventas/{sale_id}?aviso=" + quote("Venta registrada correctamente"))


@router.get("/ventas/{sale_id}", response_class=HTMLResponse)
def sale_detail(request: Request, sale_id: int):
    if current_user(request) is None:
        return redirect("/ingresar")
    with connect() as conn:
        sale = conn.execute(
            "SELECT v.*,c.nombre cliente,u.nombre vendedor FROM venta v "
            "LEFT JOIN cliente c ON c.id_cliente=v.id_cliente "
            "JOIN usuario u ON u.id_usuario=v.id_vendedor "
            "WHERE v.id_venta=?", (sale_id,)
        ).fetchone()
        if sale is None:
            raise HTTPException(404, "Venta no encontrada")
        items = conn.execute(
            "SELECT d.*,p.codigo,p.nombre FROM detalle_venta d "
            "JOIN producto p ON p.id_producto=d.id_producto "
            "WHERE d.id_venta=? ORDER BY d.id_detalle_venta", (sale_id,)
        ).fetchall()
    return render(request, "sale_detail.html", venta=sale, lineas=items)
