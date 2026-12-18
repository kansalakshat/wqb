---
name: wq-brain-alphas
description: WorldQuant BRAIN alpha research: find data fields, simulate, tune, and submit alphas. Use when the user mentions WorldQuant, BRAIN, alphas, or IQC.
---

# WorldQuant BRAIN alphas

All API work goes through [`brain.py`](brain.py) (stdlib, run from the project folder). It prints one tab-separated line per result and appends it to `brain_results.tsv`. Read only that output; the browser stays closed.

Run it as `python "<skill-dir>/brain.py" <cmd>`:

| cmd | prints |
|---|---|
| `fields <dataset> [MIN MAX]` | `id alphaCount coverage`, MATRIX only, best coverage first. Default band 450–650. |
| `sim ideas.txt` | `PASS/fail sharpe fitness turnover alphaId expr settingsDiff fails`. Ideas file: one `expr` per line, optional `\|\| {"decay":5}` overrides. |
| `check <id>` | metrics + FAIL and PENDING checks |
| `submit <id>` | `id status dateSubmitted` |
| `score` | Challenge `score rank level alphas`. |

## Steps

1. **History.** `tail -n 20 brain_results.tsv` (the file sits in the project folder). It is the source of truth for what has been tried and submitted. Done when you know the submitted alphas and the near-misses.
2. **Auth.** Needs env vars `WQ_EMAIL`, `WQ_PASSWORD`. If missing, the user sets them in their own terminal (Windows: `setx`, read from the registry so no restart is needed) so the password never enters the chat. A `BIOMETRIC:` line means the user opens that link; the script waits 5 min.
3. **Fields.** `fields <dataset>`, then pick high-coverage fields.
4. **Simulate.** Write 6–10 ideas to `ideas.txt` and run `sim ideas.txt` with `run_in_background`. Wait for the exit notification; never poll. Done when the output has one line per idea.
5. **Iterate.** Rewrite `ideas.txt` with variants of the best near-miss and re-run. Done when a line reads `PASS`.
6. **Submit.** Irreversible: submit only if the user authorized it this session ("work until submitted"); otherwise show the line and ask. Then `check <id>`, `submit <id>`. Done when status is `ACTIVE`. In the TSV, change that row's `PASS` to `SUBMITTED`.

## Reference

**Bar (USA, delay 1):** Sharpe ≥ 1.25, Fitness ≥ 1.0, turnover 1–70%, sub-universe Sharpe above its limit, self-correlation < 0.7 against submitted alphas.

**Fitness** = Sharpe × √(|returns| / max(turnover, 0.125)). Under 12.5% turnover, fitness rises only with returns. Multiply by a second ranked signal to add return; decay does not.

**Craft:**
- Wrap sparse analyst/fundamental fields in `ts_backfill(x, 60)`.
- Value: `group_rank(f / close, subindustry)` (per-share) or `f / cap` (totals).
- Best shape so far: **level × trend**, `group_rank(f / close, subindustry) * rank(ts_rank(f, 120))`.
- A new alpha must decorrelate from the submitted ones: change dataset or signal family, not just the window.

**Slots:** ~3 concurrent sims per new account (the script's pool size). A sim takes 1–3 min and keeps running server-side if its client dies.


**Fallback** (no credentials): drive the logged-in Brave page via `browser_evaluate` with [`runner.js`](runner.js). This costs far more tokens, since every call echoes its code.
