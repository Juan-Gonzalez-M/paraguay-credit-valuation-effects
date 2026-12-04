# How Much Does the Exchange Rate Move Credit Growth? Valuation Effects in Paraguay's Private Credit

Working Paper, December 2026. Juan Manuel González Masulli.

The views expressed are those of the author and do not necessarily reflect those of the Central Bank of Paraguay.

This repository reproduces the paper `paper/paper.pdf` from published data of the Banco Central del Paraguay (BCP). The paper measures how much of the guaraní growth of private credit is valuation of the foreign-currency stock (the guaraní/dollar rate applied to dollar loans) and how often removing it changes the sign of credit growth, for the aggregate (main sample from 2003, long series from 1997) and bank by bank. The analysis is descriptive.

## How to run

Requirements: Python 3.9 or later with pandas, numpy, openpyxl and matplotlib (the pinned results were produced with Python 3.9.6, pandas 2.3.3, numpy 2.0.2, openpyxl 3.1.5, matplotlib 3.9.4); for the PDF, a TeX distribution with `latexmk` and `pdflatex`. No download is needed: every input is in `data/raw/`.

1. `sh run_all.sh` checks every input by SHA-256, builds `data/derived/`, runs the analysis scripts into `results/` and fails unless the 32 files pinned in `paper/INPUTS.csv` match their SHA-256.
2. `bash paper/build.sh` writes `paper/numbers.tex`, `paper/tables/` and `paper/figures/` from those 32 files (each read only after its SHA-256 is checked) and compiles `paper/paper.pdf`; it fails on undefined references or Overfull boxes. Every number in the text is a macro of `numbers.tex`.

Set `PYTHON=/path/to/python3` to choose the interpreter for `run_all.sh`.

## Layout
- `src/build_inputs.py`: builds `data/derived/*.csv` (private credit by currency, CPI, nominal exchange rate, NSDP exchange rates, vintage) from the BCP Statistical Annex and the NSDP workbook, and checks them against `config/derived.csv`. Numbers are parsed and written the way the original R implementation did, so the derived files are byte-identical to it.
- `src/*.py`: aggregate analysis (sign changes, valuation conventions, frozen exchange rate, sample windows, the 1996-2002 audit, validation against IMF data, ratios by subperiod, tables).
- `src/banks/`: bank-level panel from the *Tablas Boletín Bancos* workbook (mergers and conversions in `config/bank_events.csv`, contemporaneous and pro forma perimeters, divergence of signs across banks).
- `paper/`: LaTeX sources, the scripts that write numbers, tables and figures, `INPUTS.csv` (pins) and the compiled `paper.pdf`.
- `paper/log/`: the dated specification log (the sealed sign rule and the register of specifications behind the paper's figures), translated into English from the author's working log.
- `config/sources.csv`: every input with publisher, official URL and SHA-256 (of the copy in `data/raw/` and of the workbook as downloaded).
- `src/clean_copies.py`: how the copies of the Statistical Annex and the NSDP workbook in `data/raw/` were made from the workbooks as downloaded (metadata only; cells unchanged).

## Data

All inputs are BCP files, redistributed in `data/raw/` under the BCP open-data licence. Three are copies of the exact workbooks used, with the metadata that name people or record internal network paths removed and every cell unchanged; `DATA_SOURCES.md` lists what was removed and gives the SHA-256 of each copy (checked by the build) and of the workbook as downloaded.

| File in `data/raw/` | Publisher and dataset | Where it is published |
|---|---|---|
| `Anexo_Estadístico_del_Informe_Económico_13_08_2026.xlsx` | BCP, Anexo Estadístico del Informe Económico, edition of 13 Aug 2026 (Cuadros 14, 24a, 60a, 60b); cleaned copy | <https://www.bcp.gov.py/informe-economico-i362> |
| `1.1 Tablas Boletín Bancos Jul26 1.xlsx` | BCP, Superintendencia de Bancos, Tablas Boletín Bancos, vintage Jul26 (sheets EEFF and Carteras); cleaned copy, the same as in the author's banking-dollarization replication package | <https://www.bcp.gov.py/en/web/institucional/boletines-estadistico-financieros> |
| `NSDP_Tipo_de_Cambio.xlsx` | BCP, National Summary Data Page, exchange rates, as downloaded on 25 Nov 2026 (months up to 2026-09 are used); cleaned copy | <https://apps.bcp.gov.py:2083/ords/ws_web/r/267/files/static/v26/FMI/Tipo%20de%20Cambio.xlsx> |
| `TCN_Referencial_Diario.xlsx` | BCP daily reference exchange rates, compiled by the author | <https://www.bcp.gov.py/webapps/web/cotizacion/monedas-historica> |

The BCP replaces these files on its site (the 13 Aug 2026 Annex has already been replaced by a later edition), so a new download will normally have another SHA-256 and `run_all.sh` stops; the copies in `data/raw/` are the ones the results were built from.

## Licence
Code (`src/`, `run_all.sh`, `paper/*.py`, `paper/build.sh`): MIT, see `LICENSE`. The paper text and figures are the author's. Data remain under the terms of their publisher, the Banco Central del Paraguay (`DATA_SOURCES.md`, section Licence and attribution).
