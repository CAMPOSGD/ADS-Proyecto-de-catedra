# Comercial Las Palmas

Proyecto de cátedra de Análisis y Diseño de Sistemas Informáticos.

## Fase dos entregada

Esta versión conserva el código recibido de la Fase 2 sin modificaciones funcionales. Los siguientes avances de la Fase 3 se registrarán en este mismo repositorio.

- `Comercial_Las_Palmas/app/`: aplicación, esquema SQL, plantillas y estilos.
- `Comercial_Las_Palmas/tests/`: pruebas existentes.
- `documentacion/`: indicaciones y rúbrica de la Fase 3 proporcionadas por el equipo.

La base SQLite, sus respaldos, los archivos de sesión y el entorno virtual se mantienen fuera del control de versiones, conforme al `.gitignore` existente. La copia local conserva los datos recibidos.

El commit `f778f36` conserva el punto de partida con el nombre **Fase dos entregada**.

## Instalación y arranque (Windows)

Ejecutar desde la raíz del repositorio con Python 3.14 (versión utilizada en las pruebas):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe .\Comercial_Las_Palmas\iniciar.py
```

Abrir http://127.0.0.1:8000. Para utilizar otro puerto, agregar `--port 8001` al último comando. Detener con Ctrl+C.

La primera ejecución crea el esquema y una cuenta de demostración `admin` / `admin` si no existe un administrador. Los siguientes arranques conservan usuarios, contraseñas y registros. En una instalación nueva no se incluyen los datos de prueba de la Fase 2: se pueden registrar desde las pantallas o copiar la base local conservada por el equipo a `Comercial_Las_Palmas/datos/comercial_las_palmas.sqlite3`, con el servidor detenido.

Las contraseñas se guardan con hash PBKDF2. Las cuentas heredadas se migran al autenticarse correctamente. La clave de sesión se conserva localmente en `datos/.session_secret`. Esta configuración está destinada a la demostración local; no exponer la cuenta de demostración en Internet.

`requirements-lock.txt` contiene las versiones completas comprobadas (incluye pruebas). `requirements.txt` enumera dependencias directas de ejecución y `requirements-dev.txt` las de desarrollo.

## Pruebas

```powershell
Set-Location Comercial_Las_Palmas
..\.venv\Scripts\python.exe -m pytest -q
```

Las pruebas trabajan con bases temporales. No utilizan la base de la demostración.

## Continuidad de la Fase 3

Ver [plan, criterios y evidencias](documentacion/FASE_3.md). La revisión visual de interfaces, Trello y la defensa siguen pendientes.

## Crear cuentas para revisar los roles

Desde la raíz del repositorio, ejecutar un comando por cuenta. Cada comando solicita una contraseña propia de al menos ocho caracteres y su confirmación; no se muestra al escribirla.

```powershell
.\.venv\Scripts\python.exe .\Comercial_Las_Palmas\crear_usuario.py --usuario compras --nombre "Encargado de compras" --rol 2
.\.venv\Scripts\python.exe .\Comercial_Las_Palmas\crear_usuario.py --usuario bodega --nombre "Encargado de bodega" --rol 3
.\.venv\Scripts\python.exe .\Comercial_Las_Palmas\crear_usuario.py --usuario vendedor --nombre "Vendedor" --rol 4
.\.venv\Scripts\python.exe .\Comercial_Las_Palmas\crear_usuario.py --usuario gerencia --nombre "Gerencia" --rol 5
```

Si una cuenta ya existe, el comando lo informa y conserva sus datos. No es necesario crearla nuevamente. El script es una herramienta local para quien administra la instalación, no una función disponible a los usuarios del sitio.

Consultar la matriz de permisos y el recorrido de revisión en [Fase 3](documentacion/FASE_3.md#incremento-2-permisos-por-rol).
