"""Crear una cuenta local para probar un rol sin publicar contraseñas."""
import argparse
import getpass
import sqlite3
from app.core import ROLES, bootstrap_admin, connect, hash_password


def main():
    parser = argparse.ArgumentParser(description="Crear un usuario de Comercial Las Palmas")
    parser.add_argument("--usuario", required=True)
    parser.add_argument("--nombre", required=True)
    parser.add_argument("--rol", required=True, type=int, choices=[r[0] for r in ROLES],
                        help="1 Administrador, 2 Compras, 3 Bodega, 4 Vendedor, 5 Gerencia")
    args = parser.parse_args()
    username, name = args.usuario.strip(), args.nombre.strip()
    if not username or len(username)>40 or not name or len(name)>120:
        parser.error("Usuario y nombre son obligatorios; máximos 40 y 120 caracteres.")
    password = getpass.getpass("Contraseña (mínimo 8 caracteres): ")
    confirmation = getpass.getpass("Repetir contraseña: ")
    if len(password)<8 or password != confirmation:
        parser.error("La contraseña debe tener al menos 8 caracteres y coincidir.")
    bootstrap_admin()
    try:
        with connect() as db:
            db.execute("INSERT INTO usuario(id_rol,nombre,usuario,clave) VALUES (?,?,?,?)",
                       (args.rol,name,username,hash_password(password)))
    except sqlite3.IntegrityError:
        parser.error("El usuario ya existe; no se modificó su cuenta.")
    print(f"Cuenta creada: {username} ({dict(ROLES)[args.rol]})")


if __name__ == "__main__":
    main()
