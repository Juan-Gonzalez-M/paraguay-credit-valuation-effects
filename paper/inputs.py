"""Source CSVs of the paper (paths relative to the repository root) and their SHA-256 pins.

Usage: python3 paper/inputs.py --write   # (re)writes paper/INPUTS.csv from the files now on disk
Both make_numbers.py and make_figures.py read every input through load(key), which fails when the file's
SHA-256 differs from INPUTS.csv, so a stale or silently regenerated input cannot reach the paper.
"""
import csv
import hashlib
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
INPUTS = {
    "serie_signo": "results/sign/serie_signo.csv",
    "tapa_muestras": "results/samples/tapa_muestras.csv",
    "r1_agregado": "results/window_checks/r1_agregado.csv",
    "t1_umbral": "results/tabulations/T1_sin_umbral.csv",
    "t1_umbral_proforma": "results/tabulations/proforma/T1_sin_umbral.csv",
    "t2_subperiodos": "results/tabulations/T2_subperiodos.csv",
    "t3_terciles": "results/tabulations/T3_terciles_de.csv",
    "t4_seis_meses": "results/tabulations/T4_tabla3_seis_meses.csv",
    "t4_variantes": "results/tabulations/T4_variantes_signo.csv",
    "t5_me_resumen": "results/tabulations/T5_me_usd_pyg.csv",
    "t5_me_serie": "results/tabulations/T5_serie_me_2003.csv",
    "sens_signo": "results/audit/sensibilidad_signo.csv",
    "t6_convenciones": "results/tabulations/T6_convenciones.csv",
    "fmi_validacion": "results/imf_validation/fmi_validacion.csv",
    "fmi_serie": "results/imf_validation/fmi_serie.csv",
    "fmi_pre2017": "results/imf_validation/fmi_validacion_pre2017.csv",
    "tc_congelado": "results/conventions/tc_congelado_2003_resumen.csv",
    "banco_cont": "results/banks/valuacion_banco_p1.csv",
    "banco_pf": "results/banks/valuacion_banco_p1_proforma.csv",
    "sistema_cont": "results/banks/valuacion_sistema_p1.csv",
    "sistema_pf": "results/banks/valuacion_sistema_p1_proforma.csv",
    "div_cont": "results/banks/divergencia_signo.csv",
    "div_pf": "results/banks/divergencia_signo_proforma.csv",
    "divrob_cont": "results/banks/divergencia_robusteces.csv",
    "divexcl_cont": "results/banks/divergencia_exclusiones.csv",
    "divsexcl_cont": "results/banks/divergencia_s_exclusiones.csv",
    "part_cont": "results/banks/participacion_me_dentro_entre.csv",
    "part_pf": "results/banks/participacion_me_dentro_entre_proforma.csv",
    "divjoint_cont": "results/banks/divergencia_conjunta.csv",
    "part_centrada": "results/banks/participacion_me_centrada.csv",
    "r7c_cocientes": "results/ratios/r7c_cocientes.csv",
    "puente": "results/banks/puente_perimetros.csv",
    "puente_sect": "results/banks/puente_sectores.csv",
    "div_margen": "results/banks/divergencia_margen.csv",
    "part_centrada_excl": "results/banks/participacion_me_centrada_exclusiones.csv",
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pins():
    with open(HERE / "INPUTS.csv", newline="") as f:
        return {r["key"]: r for r in csv.DictReader(f)}


def path(key):
    return REPO / INPUTS[key]


def load(key):
    r = pins().get(key)
    if r is None or r["path"] != INPUTS[key]:
        raise SystemExit(f"INPUTS.csv has no pin for {key}; run python3 paper/inputs.py --write")
    if sha(path(key)) != r["sha256"]:
        raise SystemExit(f"{INPUTS[key]} differs from its pin in INPUTS.csv")
    return pd.read_csv(path(key), keep_default_na=False, na_values=[""])


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        raise SystemExit("usage: python3 paper/inputs.py --write")
    with open(HERE / "INPUTS.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["key", "path", "sha256"])
        for k, p in INPUTS.items():
            w.writerow([k, p, sha(REPO / p)])
    print(f"wrote {len(INPUTS)} pins to {HERE / 'INPUTS.csv'}")
