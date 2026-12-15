Inputs of the paper: four files of the Banco Central del Paraguay (BCP) data. `DATA_SOURCES.md` at the repository
root describes each one and gives the SHA-256 the build checks.

Not redistributed. The bulletin comes from the BCP page given in `DATA_SOURCES.md`. The BCP has replaced the 13 August 2026
edition of the Statistical Annex: exact replication requires that edition
(no copy is in or offered by this repository; this is a declared limitation, see `README.md`, and the full replication requires that edition). Save the workbooks in a folder and run `python3 data/download.py --from <folder>`, which checks them and puts them here:
- Anexo_Estadístico_del_Informe_Económico_13_08_2026.xlsx  (workbook as published by the BCP)
- 1.1 Tablas Boletín Bancos Jul26 1.xlsx                    (workbook as published by the BCP; bank-level data)

In the repository, under the BCP open-data licence:
- NSDP_Tipo_de_Cambio.xlsx                                 (copy without personal or path metadata, downloaded 25 Nov 2026)
- TCN_Referencial_Diario.xlsx                              (compiled by the author; author's name removed from the file properties)
