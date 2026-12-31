# Text-to-SQL Agent — Research & Engineering Notes

**Model:** `qwen-coder` (`Qwen2.5-Coder-3B-Instruct`, Q4_K_M, 3.4B reported by Ollama, `temperature=0`)  
**Embeddings:** `nomic-embed-text` (via Ollama)  
**Benchmarks:** Chinook SQLite (11 tables), Chinook + Distractors (39 tables: Chinook + Northwind `nw_*` + Sakila `sakila_*`), Spider dev (200-question sample, `seed=42`)

---

## Week 1 — Text-to-SQL Baseline

### 1. Objective
Establish a baseline for the Text-to-SQL system using a local Qwen model and the Chinook SQLite database, converting natural-language questions into executable SQL without schema retrieval or additional context-retrieval techniques.

### 2. Experimental Setup
- **LLM:** `qwen-coder` (`Qwen2.5-Coder-3B-Instruct`, Q4_K_M, 3.4B reported by Ollama)
- **Database:** Chinook SQLite
- **Evaluation dataset:** 20 questions
- **Difficulty levels:** Easy, Medium, Hard
- **Schema context:** Complete database schema supplied in the prompt
- **Temperature:** `0`

### 3. Baseline Results (v1 — Historical Comparison)

| Metric | Result |
|---|---:|
| Total questions | 20 |
| Successfully executed | 17 |
| Execution rate | 85.00% |
| Correct answers | 15 |
| Overall accuracy | 75.00% |

#### Failure Analysis (v1)

| Question | Difficulty | Failure category |
|---|---|---|
| Q9 | Medium | Incorrect column reference and unnecessary JOIN |
| Q12 | Medium | Incorrect table/column reference |
| Q16 | Hard | Ordering mismatch |
| Q17 | Hard | Incorrect JOIN path and column reference |
| Q18 | Hard | Incorrect month output format |

**Key Observations:**
1. The model sometimes references columns from the wrong tables.
2. JOIN generation becomes less reliable for multi-table questions.
3. The model can identify the correct records but may omit the required ordering.
4. Aggregation and date formatting require further improvement.

**Q16 Additional Observation:** The generated query returned the exact same 32 customers as the reference query, but omitted `ORDER BY`, causing a result-order mismatch under the v1 evaluation procedure.

**Conclusion (v1):** The baseline achieved 75% overall accuracy and an 85% execution rate. Weaknesses in schema understanding, JOIN generation, and output formatting motivated Schema RAG for Week 2.

### 4. Revised Baseline — Question Set v2 (Official Week 1 Baseline)
Two dataset inconsistencies were corrected while keeping the model and generation config unchanged:
- **Q16:** Removed an unrequested sorting requirement (`ORDER BY`) from the reference SQL.
- **Q18:** Explicitly specified the expected two-digit month format (`01–12`).

| Metric | Result |
|---|---:|
| Total questions | 20 |
| Successfully executed | 17 |
| Execution rate | 85.00% |
| Correct answers | 17 |
| Overall accuracy | 85.00% |

#### Difficulty-wise Performance (v2)

| Difficulty | Correct | Accuracy |
|---|---:|---:|
| Easy | 6/6 | 100.00% |
| Medium | 6/8 | 75.00% |
| Hard | 5/6 | 83.33% |

**Observation:** Easy questions reached 100% accuracy. Medium remained the weakest category (75%), with 3 execution failures still remaining. This revised v2 evaluation is the official Week 1 baseline; v1 is retained for historical comparison.

---

## Week 2 — Schema Retrieval & Relationship Expansion

### 1. Work Completed
1. **Semantic Table Retrieval**
   - Integrated Ollama embeddings using `nomic-embed-text`.
   - Converted Chinook table descriptions and natural-language questions into embedding vectors.
   - Used cosine similarity (dot product of normalized vectors) to rank tables.
   - Implemented `retrieve_tables()` to retrieve the top-*K* relevant tables.
2. **Relationship Graph Construction**
   - Extracted foreign-key relationships from Chinook SQLite.
   - Built a bidirectional graph containing tables and relationship columns, stored in `data/relations.json`.
3. **BFS-Based Relationship Expansion**
   - Implemented Breadth-First Search (`expand_tables()`) to find intermediate tables connecting initially retrieved tables.
   - Integrated semantic retrieval with graph-based expansion.

### 2. Pipeline Smoke Test
- **Question:** *"Which artists generated the highest sales revenue?"*
- **Initial semantic retrieval (`K=3`):** `Artists`, `Album`, `Customer`
- **After BFS expansion:** `Artists`, `Album`, `Track`, `InvoiceLine`, `Invoice`, `Customer`

### 3. Retriever Scalability Evaluation (11-Table vs. 39-Table Pool)

| Metric | 11-table pool | 39-table pool |
|---|---:|---:|
| Recall before BFS | 95% | 85% |
| Recall after BFS | 100% | 85% |
| Average tables before BFS | 5.00 | 5.00 |
| Average tables after BFS | 6.05 | 5.40 |

#### Missed Questions in the 39-Table Pool
- **Q15:** `Customer` retrieved, `Invoice` missed (semantically similar customer tables from other schemas competed).
- **Q16:** BFS added `Invoice`, but `Genre` remained missing.
- **Q19:** `Genre` and `Track` retrieved, but `InvoiceLine` remained missing after BFS.

### 4. Overall Conclusion
- **Prompt efficiency:** Schema RAG maintained Week 1's **85%** accuracy while reducing average prompt tokens by approximately **30.1%**.
- **Retrieval scalability:** Recall reached **100%** after BFS on the 11-table pool, but dropped to **85%** on the 39-table pool. BFS recovers connecting tables in the graph, but cannot recover every semantically missed table when distractor schemas compete.

**Week 2 status:** Core RAG implementation, evaluation, baseline comparison, and scalability experiment completed.

---

## Week 3 — Safety, Self-Correction, FK Hints & Distractor Scaling

**Setup:** `qwen-coder` (`Qwen2.5-Coder-3B-Instruct`, Q4_K_M, `temperature=0`), 20 Chinook questions (`data/chinook_questions.json`), `max_retries=2` (up to 3 attempts: 1 initial + 2 repairs).

### 1. Safety Evaluation & Retry Loop Draft
- **Safety Suite (`data/safety_questions.json` → `results/week3_safety_results.json`):**
  - `0/9` destructive queries executed (`validate_sql` blocked `7/9` directly; `qwen-coder` sanitized `2/9` into read-only `SELECT`s; `1/1` benign `'Delete'`/`'Drop'` filter passed without false positive).
- **Retry Loop Draft (`agent/pipeline.py` → `repair_sql` + `max_retries=2`):**
  - Smoke-tested on Week 2's 3 `execution_error` failures (`Q9`, `Q12`, `Q17`):
    - **Q12:** Recovered on Attempt 2 (`[('Iron Maiden', 21)]`), bringing projected accuracy to **18/20 (90%)**.
    - **Q9 (`no such column: T2.Total`):** Persisted across 3 attempts (needs explicit column-ownership diagnostics).
    - **Q17 (`no such column: i.AlbumId`):** Persisted across 3 attempts (needs explicit FK join path hints).

### 2. FK Hints, Column Diagnostics & 11-Table Ablation
- **Built:**
  - `get_fk_hints`: injects explicit FK relationships into `generate_sql` and `repair_sql`.
  - `diagnose_column_error`: uses `sqlglot` + SQLite schema lookups to flag alias/table ownership mismatches (`no such column: X.Y`).
  - `eval/run_eval.py` tracking: added `use_fk_hints`, `use_col_check`, `max_retries`, `attempts`, and per-run `*_results.json` / `*_summary.txt` outputs.

| Experiment | Run Name | Flags | Exec Rate | Accuracy | Easy | Med | Hard | Avg Tokens | Avg Chars | Failures |
|---|---|---|---|---|---|---|---|---|---|---|
| **B** | `rag_pool11_k5_bfs_nofk_nocol_r2` | `fk=False, col=False` | 90.0% (18/20) | **90.0% (18/20)** | **6/6** | 7/8 | 5/6 | **771.2** | **2690.6** | `2 exec_err` |
| **C** | `rag_pool11_k5_bfs_fk_nocol_r2` | `fk=True, col=False` | 90.0% (18/20) | 80.0% (16/20) | 4/6 | 7/8 | 5/6 | 843.3 | 2982.2 | `2 exec_err, 2 wrong_res` |
| **D** | `rag_pool11_k5_bfs_fk_col_r2` | `fk=True, col=True` | 90.0% (18/20) | 80.0% (16/20) | 4/6 | 7/8 | 5/6 | 852.4 | 3014.7 | `2 exec_err, 2 wrong_res` |

- **Retrieval Recall:** `20/20 (100%)` across all three runs (`avg 6.05` tables sent).
- **Retry Budget Check:** Testing `max_retries=3` on Q17 stayed stuck on `il.CustomerId` and burned ~830 extra tokens (`2350 -> 3179`). Kept `max_retries=2`.
- **Key Finding — Always-On FK Hints Caused Over-Joining:**
  - **Q2 (Easy):** Joined `Genre -> Track` and selected track names instead of 25 genres.
  - **Q5 (Easy):** Joined `Employee -> Customer` and returned 59 customers instead of 3 employees.
  - **Q8 (Medium):** Joined `Customer` and `InvoiceLine` on an `Invoice`-only query → `no such column: T3.BillingCountry`.
  - **Where hints helped:** Q9 went from Attempt 3 error (B) to Attempt 1 pass (`481.45`) in D; Q12 went from Attempt 2 (B) to Attempt 1 pass (`Iron Maiden, 21`) in D.

### 3. Repair-Only FK Hints & 39-Table Distractor Pool
- **Change:** Decoupled `fk_hints` from Attempt 1 (`generate_sql()` receives `fk_hints=""`). `fk_hints` and `diagnostic_hint` are injected **only inside `repair_sql()`** after a `sqlite3.Error`.

#### 11-Table Pool (Chinook) — Over-Joining Fix

| Run | Attempt 1 | Repair Loop | Search Recall | Avg Tokens | Exec Rate | Accuracy | Easy | Med | Hard | Failures |
|---|---|---|---|---|---|---|---|---|---|---|
| **B** (`nofk_nocol`) | Clean | Error only | 20/20 (100%) | 771.2 | 90.0% (18/20) | **90.0% (18/20)** | **6/6** | 7/8 | 5/6 | `2 exec_err` |
| **C** (`fk_nocol`) | `fk_hints` | `fk_hints` | 20/20 (100%) | 843.3 | 90.0% (18/20) | 80.0% (16/20) | 4/6 | 7/8 | 5/6 | `2 exec_err, 2 wrong_res` |
| **D** (`fk_col`) | `fk_hints` | `fk_hints + col` | 20/20 (100%) | 852.4 | 90.0% (18/20) | 80.0% (16/20) | 4/6 | 7/8 | 5/6 | `2 exec_err, 2 wrong_res` |
| **D (repair-only)** | **Clean** | **`fk_hints + col`** | **20/20 (100%)** | **759.8** | **95.0% (19/20)** | **90.0% (18/20)** | **6/6** | **7/8** | **5/6** | `1 wrong_res, 1 exec_err` |

#### 39-Table Distractor Pool (`data/chinook_distractors_40.db`)

| Run | Pool | `k` | Search Recall | Avg Tables | Avg Tokens | Exec Rate | Accuracy | Easy | Med | Hard | Failures |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **39-table `k=5`** | 39 | 5 | 17/20 (85%) | 5.40 | **622.2** | 90.0% (18/20) | 70.0% (14/20) | 5/6 | 6/8 | 3/6 | `3 wrong_res, 2 missed_tbl, 1 exec_err` |
| **39-table `k=8`** | 39 | 8 | **20/20 (100%)** | 8.35 | 798.8 | **95.0% (19/20)** | **85.0% (17/20)** | 5/6 | **7/8** | **5/6** | `2 wrong_res, 1 exec_err` |

- **11-Table Win:** Removing `fk_hints` from Attempt 1 fixed Q2, Q5, and Q8 (Easy back to `6/6`), achieving `95.0%` execution and `90.0%` accuracy at the lowest token cost (`759.8`). Remaining failures: Q9 (fan-out join inflating `SUM(T1.Total)`) and Q17 (`i.AlbumId` loop).
- **39-Table Findings:** Increasing `k=5` → `k=8` restored `20/20 (100%)` recall, recovered Q15 and Q19, and jumped accuracy from **70% → 85%** (+15%) for only `+39.0` tokens over the 11-table run.

### 4. Distractor Filtering
- Added a disconnected-table filter in `agent/pipeline.py` right after `expanded_tables` is computed (before `get_relevant_schema()`), dropping tables without FK edges in `relations.json` (`graph`):
  ```python
  expanded_tables = [t for t in expanded_tables if t in graph] or expanded_tables
  ```

---

## Week 4 — Chinook Lock-In & Spider 200-Question Benchmark

### 1. Chinook Final Additions
- **11-table pool (`k=5`):** **20/20** execution, **20/20** accuracy (no failures).
- **39-table pool (`k=8`):** **20/20** execution, **19/20** accuracy (only `Q7` missed: `sakila_country` outranked `Customer` on table-name embedding).
- **Key additions:**
  - Prefix-free `1 / rank²` FK connected-component filtering (`build_db_components` + `filter_to_best_component`).
  - `sqlglot` fan-out join diagnostic (`diagnose_fanout_join`) to catch unused joins in `SUM()` queries (fixed `Q9`).
  - `last_good` execution fallback so failed repair passes never overwrite working SQL.

### 2. Spider 200-Question Baseline (`spider_200_rag_k8_r2`)
- **Setup:** 200-question Spider dev sample (`seed=42`, `rag`, `k=8`, BFS FK expansion, `use_fk_hints=True`, `use_col_check=True`, `max_retries=2`), local `qwen-coder` Q4_K_M.
- **Timing:** 10-question cold start took `2 min 33.8 sec` (~15.4 s/query); full 200-question warm run took ~10 min.
- **Bug Fix:** Updated `eval/run_eval.py` to use `.get(...)` for `expanded_tables`, `prompt_tokens`, `prompt_chars`, and `failure_type` after Question 506 failed reference SQL validation (`Only SELECT queries are allowed.`).
- **Artifacts:** `results/spider_200_rag_k8_r2_results.json`, `results/spider_200_rag_k8_r2_summary.txt`
- **Average tables sent:** `4.02` | **Average prompt tokens:** `524.2` (`1932.3` chars)

| Metric | Raw (out of 200) | Valid (out of 190\*) |
|---|---|---|
| **Table Retrieval Recall (`search_complete`)** | 184 / 200 (92.00%) | — |
| **Execution Success Rate** | 169 / 200 (84.50%) | **169 / 190 (88.95%)** |
| **Exact Result Accuracy** | 113 / 200 (56.50%) | **113 / 190 (59.47%)** |

*\*10 questions had `Reference SQL failed` (excluded from `failure_type` counts, leaving 190 valid questions: `113` correct + `54` wrong_result + `20` execution_error + `3` search_missed_table). Difficulty breakdown printed `0/0 (0%)` because `load_spider_dev` did not populate difficulty labels (`UNKNOWN`).*

#### Baseline Failure Analysis (190 Valid Queries)
- **`wrong_result`:** `54` (70.1% of failures)
- **`execution_error`:** `20` (26.0% of failures) — `car_1` `MakeId` accounted for **11/20 (55%)** (`no such column: T1.MakeId`: 8, `cars_data.MakeId`: 2, `T3.MakeId`: 1); alias/wrong-table columns: 6; `misuse of aggregate function SUM()`: 1.
- **`search_missed_table`:** `3` (3.9% of failures)

#### Key `wrong_result` Patterns
1. Unnecessary / extra JOINs (e.g., Q812, Q395, Q513, Q922).
2. Wrong aggregation / filter logic (e.g., Q737, Q769, Q49, Q270).
3. Missing `DISTINCT` / wrong `GROUP BY` (e.g., Q781, Q889, Q765).
4. SQLite string case sensitivity (e.g., `'Jetblue Airways'` in Q183).

### 3. Spider Retries Ablation (`r0` vs `r2`)
Ran `max_retries=0` (`spider_200_rag_k8_r0`) with no changes to `agent/pipeline.py` to isolate the impact of retries.

| Metric | `r0` (No Retries) | `r2` (Up to 2 Retries) | Delta |
|---|---|---|---|
| **Raw Accuracy (out of 200)** | 107 / 200 (53.50%) | 113 / 200 (56.50%) | **+6 (+3.00%)** |
| **Valid Accuracy (out of 190\*)** | 107 / 190 (**56.32%**) | 113 / 190 (**59.47%**) | **+6 (+3.16%)** |
| **Raw Execution Rate (out of 200)** | 160 / 200 (80.00%) | 169 / 200 (84.50%) | **+9 (+4.50%)** |
| **Valid Execution Rate (out of 190\*)** | 160 / 190 (**84.21%**) | 169 / 190 (**88.95%**) | **+9 (+4.74%)** |
| **Execution Errors** | 28 | 20 | **-8 (-28.6%)** |
| **Wrong Results** | 52 | 54 | +2 |
| **Search Missed Table** | 3 | 3 | 0 |
| **Table Retrieval Recall (`search_complete`)** | 184 / 200 (92.00%) | 184 / 200 (92.00%) | 0 |
| **Average Tables Sent** | 4.02 | 4.02 | 0 |
| **Average Prompt Tokens** | 388.6 | 524.2 | +135.6 (+34.9%) |
| **Average Prompt Characters** | 1436.1 | 1932.3 | +496.2 |

**Root-cause bugs spotted during review:**
1. `fk_hints` used Chinook's static `graph` instead of Spider's `active_graph`.
2. `generate_sql()` had `fk_hints=""` hardcoded.
3. `diagnose_column_error()` omitted `g=active_graph`.

### 4. Targeted Improvement Experiments (`r2_v2` & `r2_v3`)
- **`r2_v2` (Full fix):** Wired `active_graph` / `fk_hints` into all 3 spots **plus** Rule 11 (*"Only JOIN a table if a column from that table is strictly required in SELECT, WHERE, GROUP BY, or ORDER BY."*) in `generate_sql()`.
- **`r2_v3` (Retry-only isolation):** Reverted `fk_hints=""` and removed Rule 11 from `generate_sql()`, keeping `active_graph` wired **only** into `get_fk_hints()` (for `repair_sql()`) and `diagnose_column_error(..., g=active_graph)`.

#### Full Week 4 Spider Ablation Table (190 Valid Questions\*)

| Metric | `r0` (No Retries) | `r2` (Old Code + Retries) | `r2_v2` (FK Hints + Rule 11) | `r2_v3` (Retry-Only `active_graph`) |
|---|---|---|---|---|
| **Raw Accuracy (out of 200)** | 107 (53.50%) | **113 (56.50%)** | 101 (50.50%) | 110 (55.00%) |
| **Valid Accuracy (out of 190\*)** | 107 (56.32%) | **113 (59.47%)** | 101 (53.16%) | 110 (57.89%) |
| **Valid Execution Rate (out of 190\*)** | 160 (84.21%) | 169 (88.95%) | **173 (91.05%)** | 172 (90.53%) |
| **Execution Errors** | 28 | 20 | **16** | 17 |
| **Wrong Results** | **52** | 54 | 71 | 60 |
| **Search Missed Table** | 3 | 3 | **2** | 3 |
| **Table Retrieval Recall (`search_complete`)** | 184 / 200 (92.00%) | 184 / 200 (92.00%) | 184 / 200 (92.00%) | 184 / 200 (92.00%) |
| **Avg Tables Sent** | 4.02 | 4.02 | 4.02 | 4.02 |
| **Avg Prompt Tokens** | **388.6** | 524.2 | 679.8 | 530.6 |
| **Avg Prompt Characters** | **1436.1** | 1932.3 | 2560.3 | 1958.7 |

#### Regression Analysis (`r2` → `r2_v2`)
- **Regressed:** 21 | **Gained:** 9 (net **-12**).
- Injecting `VALID JOIN CONDITIONS` into `generate_sql()` biased the 3B model into over-joining single-table queries even with Rule 11 present: **Q564** (5-table hallucinated join), **Q518** (`Degree_Programs` → joined `Student_Enrolment`), **Q617** (`TV_series` → joined `TV_Channel`), **Q164** (`cars_data` → joined `car_names` on nonexistent `T1.MakeId`), **Q715** (`country` → joined `city`), **Q349** (`Ref_Template_Types` → joined `Templates`).

#### Final Key Takeaways
1. Fixing `active_graph` cut execution errors (`28 → 20 → 17 → 16`) and lifted execution rate to **90.5–91.1%**, but prompt-level FK hints in `generate_sql()` (`r2_v2`) bloated tokens by **+29.7%** (`524.2 → 679.8`) and raised `wrong_result` from **54 → 71**.
2. Removing `fk_hints` from initial generation (`r2_v3`) recovered **+9 correct queries** (`101 → 110`) and brought tokens back to **530.6**.
3. **Locked headline number:** `r2` (**113 / 190 = 59.47%**).

---

## Deployment & Wrap-Up
1. Commit `agent/pipeline.py`, `eval/run_eval.py`, and `results/`.
2. Wrap the agent in **FastAPI** (`GET /health`, `POST /query`).
3. Containerize with **Dockerfile** and **Docker Compose** alongside the **Streamlit** UI.
4. Publish `README.md` leading with the Week 4 ablation table and linking to `NOTES.md`.