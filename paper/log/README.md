# Dated specification log

This folder contains an English translation of the dated log the author kept in Spanish, at the time, in a private working repository. Its dates and private commit references document the chronology the author reports. They cannot be verified independently here, because the originals and their commits are not published. The Spanish copy was taken on 2026-12-02 21:09 -03. The translation changes the language only: dates, identifiers, figures, rules, thresholds and results are as recorded.

- `sign_rule_sealed.md`: the sign-reversal decision rule, with the hash and time of the private commit that sealed it.
- `spec_register.csv`: the rows of the author's run register behind the paper's figures (ids `P*`, `R*`, `S*`, `SIG-*`), same rows and same order. Each row records a specification, a statistic, a check or a correction, so one run can fill several rows.

## Reading `spec_register.csv`
- `date` is the timestamp recorded for the entry (`-03` = Paraguay time). `commit` is a commit of the author's private working repository, or (prefix `FCI`) of the private development history of this code; neither history is published, so these hashes cannot be resolved in this repository. "uncommitted" means the code had not yet been committed at that time. Twelve rows (`S2-001` to `S2-008` and `S3-001` to `S3-004`, written 2026-12-01 between 20:39 and 20:47 -03) were recorded without a commit hash; for them the date is the only timestamp.
- `coef`, `se`, `ci_low`, `ci_high`, `p`, `id` and `date` are byte for byte as recorded, and so is `n` except in two rows where the cell holds words: `S4-001` (`115 meses` → `115 months`) and `S4-007` (`94 por tercil` → `94 per tercile`). In free-text columns numbers are also written as recorded, so some entries use a decimal comma (`0,48`) and others a decimal point.
- `file` points to the public script of this repository behind the recorded output (`src/...`, `paper/...`), or gives its invocation with arguments. It is empty when the output came from an internal check with no public equivalent (comparisons with the author's earlier package, explained below). Output file names and statistic, variable and version names (`serie_signo.csv`, `i_prop_signo_distinto`, `principal`, `R-nom`, `ME_sola`, ...) are kept in Spanish because the public scripts still use them.
- References to internal planning documents are replaced by neutral descriptions ("internal analysis plan §4.1", "internal measurement note §1.3", "internal port plan, item n"). Reviews of the work are described as "external review" or "independent check", with their round and finding number where the original had one. Mentions of the author's internal work sessions are rendered as "the author" or dropped.
- Labels: ME = foreign-currency (dollar) credit, MN = guaraní credit; C24a, C60a, C60b = tables of the BCP Statistical Annex; ENDE/ENDA = NSDP end-of-period / period-average exchange rate; "04" = the author's banking-dollarization replication package, v1.1.0; D1, D2, P1, P3, P4, R4, R5, F1-F4, C1-C3, E05 = internal labels of designs, conventions, tolerances and bank events (the bank events are in `config/bank_events.csv`); `n/a` translates the original `ne`.
- Row `R4-001` contains an unquoted comma in its specification in the Spanish file, which shifted its last fields one column to the right; here the specification is quoted, so each value sits in its own column. Its content is unchanged.

## Commitment to the Spanish originals
SHA-256 of the three Spanish files from which this translation was made (the originals are not published):

| File (Spanish original) | SHA-256 |
|---|---|
| `README.md` | `aa61c6d37d6839826b3db0cc3094f084bd2a1f5583e2141307c1deb5a99bdea6` |
| `sign_rule_sealed.md` | `13ef1c60582683907009c8f6bfc65baa41fa6d299ac2a2be4cb68cc494258a0a` |
| `spec_register.csv` | `be4ea8f9415fb70237413e13527557bc65a70431da8c84e65bbd9b0522186e1c` |
