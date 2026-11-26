PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS rol (
 id_rol INTEGER PRIMARY KEY,
 nombre TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS usuario (
 id_usuario INTEGER PRIMARY KEY AUTOINCREMENT,
 id_rol INTEGER NOT NULL REFERENCES rol(id_rol),
 nombre TEXT NOT NULL,
 usuario TEXT NOT NULL UNIQUE COLLATE NOCASE,
 clave TEXT NOT NULL,
 activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0,1))
);
CREATE TABLE IF NOT EXISTS categoria (
 id_categoria INTEGER PRIMARY KEY AUTOINCREMENT,
 nombre TEXT NOT NULL UNIQUE COLLATE NOCASE
);
CREATE TABLE IF NOT EXISTS marca (
 id_marca INTEGER PRIMARY KEY AUTOINCREMENT,
 nombre TEXT NOT NULL UNIQUE COLLATE NOCASE
);
CREATE TABLE IF NOT EXISTS producto (
 id_producto INTEGER PRIMARY KEY AUTOINCREMENT,
 codigo TEXT NOT NULL UNIQUE COLLATE NOCASE,
 nombre TEXT NOT NULL,
 modelo TEXT NOT NULL DEFAULT '',
 precio_venta NUMERIC NOT NULL CHECK (precio_venta >= 0),
 id_categoria INTEGER NOT NULL REFERENCES categoria(id_categoria),
 id_marca INTEGER NOT NULL REFERENCES marca(id_marca),
 existencia_minima INTEGER NOT NULL DEFAULT 0 CHECK (existencia_minima >= 0),
 activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0,1))
);
CREATE TABLE IF NOT EXISTS proveedor (
 id_proveedor INTEGER PRIMARY KEY AUTOINCREMENT,
 nombre TEXT NOT NULL,
 telefono TEXT,
 correo TEXT
);
CREATE TABLE IF NOT EXISTS producto_proveedor (
 id_producto INTEGER NOT NULL REFERENCES producto(id_producto),
 id_proveedor INTEGER NOT NULL REFERENCES proveedor(id_proveedor),
 PRIMARY KEY (id_producto, id_proveedor)
);
CREATE TABLE IF NOT EXISTS cliente (
 id_cliente INTEGER PRIMARY KEY AUTOINCREMENT,
 nombre TEXT NOT NULL,
 telefono TEXT,
 correo TEXT
);
CREATE TABLE IF NOT EXISTS compra (
 id_compra INTEGER PRIMARY KEY AUTOINCREMENT,
 id_proveedor INTEGER NOT NULL REFERENCES proveedor(id_proveedor),
 id_usuario INTEGER NOT NULL REFERENCES usuario(id_usuario),
 fecha TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 estado TEXT NOT NULL DEFAULT 'REGISTRADA' CHECK (estado IN ('REGISTRADA','RECIBIDA'))
);
CREATE TABLE IF NOT EXISTS detalle_compra (
 id_detalle_compra INTEGER PRIMARY KEY AUTOINCREMENT,
 id_compra INTEGER NOT NULL REFERENCES compra(id_compra),
 id_producto INTEGER NOT NULL REFERENCES producto(id_producto),
 cantidad INTEGER NOT NULL CHECK (cantidad > 0),
 costo_unitario NUMERIC NOT NULL CHECK (costo_unitario >= 0)
);
CREATE TABLE IF NOT EXISTS recepcion (
 id_recepcion INTEGER PRIMARY KEY AUTOINCREMENT,
 id_compra INTEGER NOT NULL UNIQUE REFERENCES compra(id_compra),
 id_usuario INTEGER NOT NULL REFERENCES usuario(id_usuario),
 fecha TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 confirmada INTEGER NOT NULL DEFAULT 1 CHECK (confirmada IN (0,1))
);
CREATE TABLE IF NOT EXISTS existencia (
 id_producto INTEGER PRIMARY KEY REFERENCES producto(id_producto),
 cantidad INTEGER NOT NULL DEFAULT 0 CHECK (cantidad >= 0)
);
CREATE TABLE IF NOT EXISTS venta (
 id_venta INTEGER PRIMARY KEY AUTOINCREMENT,
 id_cliente INTEGER REFERENCES cliente(id_cliente),
 id_vendedor INTEGER NOT NULL REFERENCES usuario(id_usuario),
 fecha TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 total NUMERIC NOT NULL CHECK (total >= 0),
 estado TEXT NOT NULL DEFAULT 'CONFIRMADA' CHECK (estado IN ('CONFIRMADA'))
);
CREATE TABLE IF NOT EXISTS detalle_venta (
 id_detalle_venta INTEGER PRIMARY KEY AUTOINCREMENT,
 id_venta INTEGER NOT NULL REFERENCES venta(id_venta),
 id_producto INTEGER NOT NULL REFERENCES producto(id_producto),
 cantidad INTEGER NOT NULL CHECK (cantidad > 0),
 precio_unitario NUMERIC NOT NULL CHECK (precio_unitario >= 0)
);
CREATE TABLE IF NOT EXISTS movimiento_inventario (
 id_movimiento INTEGER PRIMARY KEY AUTOINCREMENT,
 id_producto INTEGER NOT NULL REFERENCES producto(id_producto),
 id_usuario INTEGER NOT NULL REFERENCES usuario(id_usuario),
 fecha TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 tipo TEXT NOT NULL CHECK (tipo IN ('ENTRADA','SALIDA','AJUSTE')),
 cantidad INTEGER NOT NULL CHECK (cantidad <> 0),
 motivo TEXT,
 id_venta INTEGER REFERENCES venta(id_venta),
 id_recepcion INTEGER REFERENCES recepcion(id_recepcion),
 CHECK ((tipo = 'ENTRADA' AND cantidad > 0 AND id_recepcion IS NOT NULL AND id_venta IS NULL)
     OR (tipo = 'SALIDA' AND cantidad > 0 AND id_venta IS NOT NULL AND id_recepcion IS NULL)
     OR (tipo = 'AJUSTE' AND id_venta IS NULL AND id_recepcion IS NULL AND length(trim(coalesce(motivo,''))) > 0))
);
CREATE INDEX IF NOT EXISTS idx_producto_nombre ON producto(nombre);
CREATE INDEX IF NOT EXISTS idx_compra_proveedor ON compra(id_proveedor);
CREATE INDEX IF NOT EXISTS idx_venta_fecha ON venta(fecha);
CREATE INDEX IF NOT EXISTS idx_movimiento_producto_fecha ON movimiento_inventario(id_producto,fecha);
