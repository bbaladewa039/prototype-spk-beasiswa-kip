"""Siapkan aset statis untuk Vercel.

Vercel menyarankan aset statis berada di `public/`, bukan di `app/static`.
Skrip ini menyalin `app/static` ke `public/static` saat build.
"""

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUMBER = ROOT / "app" / "static"
TUJUAN = ROOT / "public" / "static"


def main():
    if not SUMBER.exists():
        raise SystemExit(f"Folder sumber tidak ditemukan: {SUMBER}")

    if TUJUAN.exists():
        shutil.rmtree(TUJUAN)

    shutil.copytree(SUMBER, TUJUAN)
    print(f"Aset statis disalin: {SUMBER} -> {TUJUAN}")


if __name__ == "__main__":
    main()
