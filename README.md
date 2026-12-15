# How Much Does the Exchange Rate Move Credit Growth? Valuation Effects in Paraguay's Private Credit

Working Paper, December 2026. Juan Manuel González Masulli. Repository version 1.1.3.

The views expressed are those of the author and do not necessarily reflect those of the Central Bank of Paraguay.

This repository reproduces the paper `paper/paper.pdf` from published data of the Banco Central del Paraguay (BCP). The paper measures how much of the guaraní growth of private credit is valuation of the foreign-currency stock (the guaraní/dollar rate applied to dollar loans) and how often removing it changes the sign of credit growth, for the aggregate (main sample from 2003, long series from 1997) and bank by bank. The analysis is descriptive.

## Main finding

The paper measures how large the valuation effect of exchange-rate swings is in Paraguay's private credit and how often it changes the reading of the credit cycle. Since 2003, valuation moved real credit growth by 2.78 percentage points in absolute value in the median month, yet it changed the sign of aggregate growth in only six months.

![Monthly twelve-month real growth of private credit in Paraguay, 2003 to 2026, split into guaraní credit, foreign-currency volume, valuation and prices, with measured growth drawn as a solid line and growth net of valuation as a dashed line; the two fall on opposite sides of zero in only a few months.](paper/figures/fig1_components.png)

*Real credit growth and its four components, 2003–2026 (Figure 1 of the paper): the solid line is measured growth, the dashed line growth net of valuation.*

When much of a country's credit is in dollars, a swing in the exchange rate can make credit look stalled, or stronger than it is, while loan balances have barely changed. The measurement is descriptive: it does not identify why the exchange rate or credit moved. The 2.78-point median is taken in absolute value, and the weight of valuation has risen since 2008–15 as growth net of valuation slowed. The aggregate, however, hides much of what happens below it: in the bank panel, most of the fall in the foreign-currency share of loans came from shifts in weight between banks rather than within them, under either convention for banks whose perimeter changed, and in April–June 2026 banks holding more than half of the panel's eligible credit saw their growth change sign with valuation while the panel total kept its own, although removing a single bank can make that total change sign as well.

## How to run

Requirements: Python 3.9 or later with pandas, numpy, openpyxl and matplotlib (the pinned results were produced with Python 3.9.6, pandas 2.3.3, numpy 2.0.2, openpyxl 3.1.5, matplotlib 3.9.4, listed in `requirements.txt`: `python3 -m pip install -r requirements.txt`); for the PDF, a TeX distribution with `latexmk` and `pdflatex`. Two BCP workbooks, the bank bulletin and the Statistical Annex, are used but not redistributed (`DATA_SOURCES.md` says why): get them first.

0. Save the two workbooks in a folder, then run `python3 data/download.py --from <folder>`: it accepts each one only if its SHA-256 is the one of the file used for the paper, and installs it in `data/raw/`. The script records the BCP page of each workbook but no address for the file itself, because the BCP site refuses automated downloads, so it cannot fetch them on its own. The bulletin is on the page given below; the Annex edition used (13 August 2026) has since been replaced on its page. Exact replication requires that edition (verified by its SHA-256), and no copy is included in this repository: this is a limitation of the replication, which is complete only for someone who holds that edition. This repository does not offer a copy; the full replication requires that edition. The SHA-256 tells whether a copy is the right one; it cannot supply one.
1. `sh run_all.sh` checks every source workbook by SHA-256 (the tables in `config/` are part of the repository and are versioned with it), builds `data/derived/`, runs the analysis scripts into `results/` and fails unless the 35 files pinned in `paper/INPUTS.csv` match their SHA-256.
2. `bash paper/build.sh` writes `paper/numbers.tex`, `paper/tables/` and `paper/figures/` from those 35 files (each read only after its SHA-256 is checked) and compiles `paper/paper.pdf`; it fails on undefined references or Overfull boxes. It also redraws the figure shown above, `paper/figures/fig1_components.png`, and compares it with the SHA-256 in `fig1_components.png.sha256`: a match means the PNG was reproduced byte for byte, a mismatch is reported but does not stop the build. Every number the paper estimates is a macro of `numbers.tex` (figures quoted from other studies are typed in the text).

Set `PYTHON=/path/to/python3` to choose the interpreter for `run_all.sh` and `paper/build.sh`. `run_all.sh` rebuilds the bank extracts cached in `results/banks/cache/` from the checked workbooks on every run (`KEEP_CACHE=1` reuses them, for development only).

## Layout
- `src/build_inputs.py`: builds `data/derived/*.csv` (private credit by currency, CPI, nominal exchange rate, NSDP exchange rates, vintage) from the BCP Statistical Annex and the NSDP workbook, and checks them against `config/derived.csv`. Numbers are parsed and written the way the original R implementation did, so the derived files are byte-identical to it.
- `src/*.py`: aggregate analysis (sign changes, valuation conventions, frozen exchange rate, sample windows, the 1996-2002 audit, comparison with the IMF fixed-exchange-rate convention reconstructed from BCP data, ratios by subperiod, tables).
- `src/banks/`: bank-level panel from the *Tablas Boletín Bancos* workbook (mergers and conversions, by bank code and month, in `config/perimeter_events.csv`; contemporaneous and pro forma perimeters, divergence of signs across banks).
- `paper/`: LaTeX sources, the scripts that write numbers, tables and figures, `INPUTS.csv` (pins) and the compiled `paper.pdf`.
- `paper/log/`: the dated specification log (the sealed sign rule and the register of specifications behind the paper's figures), translated into English from the author's working log, with the codes of individual institutions withheld.
- `config/sources.csv`: every source workbook with publisher, official URL, whether it is in the repository, and the SHA-256 the build checks.
- `data/download.py`: checks the two workbooks that are not redistributed against their SHA-256 and installs them in `data/raw/`.
- `src/clean_copies.py`: how the copy of the NSDP workbook in `data/raw/` was made from the workbook as downloaded, and how the author's name was removed from the exchange-rate compilation (metadata only; worksheets byte-identical).

## Data

All inputs are BCP files. The two that report data by bank or carry series the BCP attributes to a third-party vendor are not redistributed; you obtain them and `data/download.py` checks them. `DATA_SOURCES.md` describes each file and gives the SHA-256 the build checks.

| File in `data/raw/` | Publisher and dataset | In the repository? | Where it is published |
|---|---|---|---|
| `Anexo_Estadístico_del_Informe_Económico_13_08_2026.xlsx` | BCP, Anexo Estadístico del Informe Económico, edition of 13 Aug 2026 (Cuadros 14, 24a, 60a, 60b) | No (`data/download.py`) | <https://www.bcp.gov.py/informe-economico-i362> |
| `1.1 Tablas Boletín Bancos Jul26 1.xlsx` | BCP, Superintendencia de Bancos, Tablas Boletín Bancos, vintage Jul26 (sheets Carteras, EEFF, Ratios and Credito Sector) | No (`data/download.py`) | <https://www.bcp.gov.py/en/web/institucional/boletines-estadistico-financieros> |
| `NSDP_Tipo_de_Cambio.xlsx` | BCP, National Summary Data Page, exchange rates, as downloaded on 25 Nov 2026 (months up to 2026-09 are used); copy without personal or path metadata | Yes | <https://apps.bcp.gov.py:2083/ords/ws_web/r/267/files/static/v26/FMI/Tipo%20de%20Cambio.xlsx> |
| `TCN_Referencial_Diario.xlsx` | BCP daily reference exchange rates, compiled by the author | Yes | <https://www.bcp.gov.py/webapps/web/cotizacion/monedas-historica> |

The BCP replaces these files on its site (the 13 Aug 2026 Annex has already been replaced by a later edition), so a new download will normally have another SHA-256 and is refused: it is another vintage, and the results built from it can differ.

## Licence
Code (`src/`, `data/download.py`, `run_all.sh`, `paper/*.py`, `paper/build.sh`) and the technical documentation written for this repository (README files, `DATA_SOURCES.md`, `paper/log/README.md`): MIT, see `LICENSE`. The paper text, tables and figures are the author's. Data remain under the terms of their publisher, the Banco Central del Paraguay (`DATA_SOURCES.md`, section Licence and attribution); those terms do not extend to series whose rights belong to a third party.
