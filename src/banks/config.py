"""Input paths, expected SHA-256 and shared helpers of src/banks/.

The bank bulletin (Superintendencia de Bancos, BCP) is not redistributed: data/download.py puts the workbook as published
in data/raw/. The daily reference exchange-rate workbook (author's name removed from its properties) is in data/raw/
(DATA_SOURCES.md). The three
monthly series come from src/build_inputs.py (data/derived/).
"""
from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config"
OUT = ROOT / "results" / "banks"
CACHE = OUT / "cache"

# Inputs: path, expected SHA-256.
INSUMOS = {
    "boletin_jul26": (ROOT / "data/raw/1.1 Tablas Boletín Bancos Jul26 1.xlsx",
                      "3809900872e5af28e11ae86ecca29027159ffec268d9f059b4aa448bf0b76879"),
    "tcn_referencial_diario": (ROOT / "data/raw/TCN_Referencial_Diario.xlsx",
                               "68f73adedbb1df719d3a1feb67566af78c13ecc41c9012c73a463e3dd58c0be0"),
    "nsdp_fx": (ROOT / "data/derived/nsdp_fx.csv",
                "8d1d60d43cc7c8268d4f9676860f635fe51b3d256d47d0128a2a373b8c50030a"),
    "bcp_cpi": (ROOT / "data/derived/bcp_cpi.csv",
                "dbb7906230579b4c762369512a1ffe53ede14d67c95b8a928c8a35b1b3c7fd35"),
    "c24a": (ROOT / "data/derived/bcp_credit_banks_fin_private.csv",
             "462f6c98b914fcb4e8b44002bf2845b087c88362edade895d4032bd9b78d5c12"),
}

FX_CODE, PYG_CODE = 6200, 6900
CUR = {FX_CODE: "ME", PYG_CODE: "MN"}
INICIO, FIN = "2016-01", "2026-07"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def insumo(nombre: str) -> Path:
    """Verified path: stops if the file is missing or its SHA-256 differs from the expected one."""
    p, esperado = INSUMOS[nombre]
    if not p.is_file():
        raise FileNotFoundError(f"{p} is missing (README.md, section Data, says where to get it; expected SHA-256 {esperado})")
    if esperado is not None and sha256(p) != esperado:
        raise ValueError(f"SHA-256 de {p.name} no coincide con {esperado}")
    return p
