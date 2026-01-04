from __future__ import annotations

import logging
import shutil
from datetime import datetime
from pathlib import Path


def setup_logging(root: Path) -> logging.Logger:
    logger = logging.getLogger("ingestor")
    logger.setLevel(logging.INFO)

    # Evita duplicar handlers si se corre varias veces en la misma sesión
    if logger.handlers:
        return logger

    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")

    # Consola
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    # Archivo de log
    fh = logging.FileHandler(root / "ingestor.log", encoding="utf-8")
    fh.setLevel(logging.INFO)
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    return logger


def unique_destination(dest_dir: Path, filename: str) -> Path:
    """
    Evita sobrescribir si ya existe un archivo con el mismo nombre en destino.
    """
    candidate = dest_dir / filename
    if not candidate.exists():
        return candidate

    stem = candidate.stem
    suffix = candidate.suffix
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    i = 1
    while True:
        candidate2 = dest_dir / f"{stem}_{ts}_{i}{suffix}"
        if not candidate2.exists():
            return candidate2
        i += 1


def main() -> int:
    root = Path(__file__).resolve().parent
    landing = root / "landing"
    bronze = root / "bronze"
    bad_data = root / "bad_data"

    logger = setup_logging(root)

    # Asegura que existan las carpetas (por robustez)
    landing.mkdir(parents=True, exist_ok=True)
    bronze.mkdir(parents=True, exist_ok=True)
    bad_data.mkdir(parents=True, exist_ok=True)

    processed = 0
    moved_bronze = 0
    moved_bad = 0
    errors = 0

    # Recorre TODOS los archivos (incluye subcarpetas si existieran)
    for path in sorted(landing.rglob("*")):
        if not path.is_file():
            continue

        try:
            try:
                size = path.stat().st_size
            except Exception as e:
                # Si no se puede leer tamaño, lo tratamos como "bad data"
                logger.warning(f"No se pudo leer tamaño: {path.name} | {e}")
                size = 0

            dest_dir = bronze if size > 0 else bad_data
            dest_path = unique_destination(dest_dir, path.name)

            shutil.move(str(path), str(dest_path))

            if dest_dir == bronze:
                logger.info(f"Procesado: {path.name} -> Bronze")
                moved_bronze += 1
            else:
                logger.info(f"Rechazado: {path.name} -> Bad Data")
                moved_bad += 1

            processed += 1

        except Exception as e:
            errors += 1
            logger.error(f"Error con {path.name}: {e}")

    # Limpia subcarpetas vacías dentro de landing (si llegaron a existir)
    for d in sorted([p for p in landing.rglob("*") if p.is_dir()], reverse=True):
        try:
            d.rmdir()
        except OSError:
            pass

    # Resumen
    logger.info(
        f"Resumen -> procesados: {processed} | bronze: {moved_bronze} | bad_data: {moved_bad} | errores: {errors}"
    )
    return 0 if errors == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())



