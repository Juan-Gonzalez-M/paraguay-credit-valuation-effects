# Sign-reversal decision rule (sealed record)

Faithful English translation of section 4.1 of the author's internal analysis plan, as committed in the author's private working repository in commit `ec8d0018f215c065355c545375932a5aafab7533`, 2026-12-01 05:36:55 -0300, before the sign exercise was run. That commit is not part of this repository and cannot be resolved here (see `README.md`). The Spanish text was copied on 2026-12-02 21:09 -03. Dates, thresholds, figures and conditions are unchanged; numbers are written as in the original (decimal comma). References to other internal documents are replaced by neutral descriptions in square brackets.

---

### 4.1 Sign-change exercise (from an external review, item E2; contribution first): specification fixed here, before running it
- **Universe:** the same as D1 (private credit of banks and finance companies, `bcp_credit_banks_fin_private.csv`), all published months since 1996.
- **Measure:** for each month t, the year-on-year real growth of the balance (t−12 → t, the same identity as [internal measurement note] §1.3 with base t−12) and that same growth **without the valuation term** F̄Δe/C_{t−12}, with the price treatment held fixed.
- **Statistics (descriptive, no p-values):** (i) share of months in which the two series have different signs; (ii) distribution of |valuation| in pp (median, p90, maximum); (iii) the same two, conditional on terciles of the year-on-year |Δlog e|; (iv) the list of episodes with a change of sign during 3 or more consecutive months; (v) the foreign-currency (ME) portfolio alone, in USD and in PYG, with the example of 2026-04: +21,8 % in USD against −8,8 % in PYG ([internal certified-panel note], line 61).
- The overlapping (year-on-year) months are stated; nothing is inferred from the share.
- **Declared robustness:** the nominal version and the base t−1 → t+12 of D1.

#### Decision rule (written 2026-12-01 05:36 -03, [step 1 of the internal work plan for the sign exercise], before running the exercise and before knowing the novelty verdict; committed before step 3)
It is applied as is, without reinterpretation after seeing the numbers. The thresholds are an a priori judgement of the author, set by what a central-bank reader would consider "changes the diagnosis", not by any data of the exercise.

**Object.** The three conditions are evaluated on the **main series**: **total** private credit (MN + ME) of the D1 universe, **real** year-on-year growth t−12 → t, with and without the valuation term F̄Δe/C_{t−12}. What the ME portfolio alone gives (statistic v) does **not** count for the rule: it illustrates, it does not decide.

**Conditions (exact definitions):**
- **C1 — frequency.** Share of months with sign(g_total) ≠ sign(g_sin_valuación), over all months in which both series are defined. Met if **≥ 10 %**. A value of exactly 0 counts as a sign different from any non-zero value (zero-measure case; how many there are is reported).
- **C2 — magnitude.** p90 of |valuation| = |g_total − g_sin_valuación| in pp of year-on-year growth, over all months. Met if **≥ 2,0 pp**.
- **C3 — persistence and recurrence.** Episodes = runs of **3 or more consecutive months** with different signs (runs separated by one month are not merged). Met if there are **at least 3 episodes** and **at least 2 of them start outside 2008-01…2009-12** (so that it does not depend on the episode that already weighs on D1-P1).

**Robustness of the rule.** Each condition met in the main series is recomputed in the two declared robustness versions (nominal; base t−1 → t+12). If a condition is met in the main series but **fails in both** robustness versions, it counts as **not met**. If it fails in only one, it counts as met and the disagreement is reported.

**Result of the exercise:**
- **Strong:** C1, C2 and C3 are met.
- **Intermediate:** exactly two are met.
- **Weak:** one or none is met.

**Cross with the novelty verdict ([internal novelty assessment]):**
- **N-a** — neither the measure nor the exercise is published for Paraguay.
- **N-b** — the measure (credit without valuation or at a constant exchange rate) is already published or used for Paraguay (BCP, IMF or other), but nobody quantifies the frequency and magnitude of sign changes for Paraguay.
- **N-c** — the exercise on the frequency and magnitude of sign changes is already published for Paraguay.
- **N-?** — could not be verified (illegible pages): the rule is applied as N-b and flagged for the author.

| | Strong | Intermediate | Weak |
|---|---|---|---|
| **N-a** | **recentred measurement**; the sign exercise goes in the title and the abstract | **recentred measurement**; the sign exercise is a section, not the title | **alternative 1** (measurement note) |
| **N-b / N-?** | **recentred measurement**; the paper cites the existing measure and sells the exercise, not the measure | **alternative 1** | **alternative 1** |
| **N-c** | **alternative 1**; the exercise is presented as an update and the antecedent is cited | **alternative 1** | **alternative 1** |

**What the rule does not decide.** The journal comes out of step 5 of [the internal work plan for the sign exercise], conditional on the design that this table gives. D2 and D2R enter the recentred measurement as sensitivity (the author's decision 7) and stay out in alternative 1. No condition has a p-value: it is descriptive, with overlapping (year-on-year) months that are stated. Any variant computed outside the main series and the two robustness versions goes to the register with `favourable` empty and does not change the result.
