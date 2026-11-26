"""Iniciar la aplicación local desde cualquier directorio."""
import argparse
from pathlib import Path

import uvicorn


def main():
    parser = argparse.ArgumentParser(description="Comercial Las Palmas")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run("app.main:app", host="127.0.0.1", port=args.port,
                app_dir=str(Path(__file__).resolve().parent))


if __name__ == "__main__":
    main()
