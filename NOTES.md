# Week 1 — Text-to-SQL Baseline

## 1. Objective

Establish a baseline for the Text-to-SQL system using a local Qwen model and the Chinook SQLite database.

The objective was to evaluate the model's ability to convert natural-language questions into executable SQL queries without schema retrieval or additional context-retrieval techniques.

## 2. Experimental Setup

- **LLM:** qwen-coder (Qwen2.5-Coder-3B-Instruct, Q4_K_M, 3.4B reported by Ollama)
- **Database:** Chinook SQLite
- **Evaluation dataset:** 20 questions
- **Difficulty levels:** Easy, Medium, Hard
- **Schema context:** Complete database schema supplied in the prompt
- **Temperature:** 0

## 3. Baseline Results

| Metric | Result |
|---|---:|
| Total questions | 20 |
| Successfully executed | 17 |
| Execution rate | 85.00% |
| Correct answers | 15 |
| Overall accuracy | 75.00% |

## 4. Failure Analysis

Five questions were classified as incorrect.

| Question | Difficulty | Failure category |
|---|---|---|
| Q9 | Medium | Incorrect column reference and unnecessary JOIN |
| Q12 | Medium | Incorrect table/column reference |
| Q16 | Hard | Ordering mismatch |
| Q17 | Hard | Incorrect JOIN path and column reference |
| Q18 | Hard | Incorrect month output format |

### Key Observations

1. The model sometimes references columns from the wrong tables.
2. JOIN generation becomes less reliable for multi-table questions.
3. The model can identify the correct records but may omit the required ordering.
4. Aggregation and date formatting require further improvement.

### Question 16 — Additional Observation

The generated query returned exactly the same 32 customers as the reference query. However, the generated query did not include `ORDER BY`, so the result order differed.

This was classified as incorrect by the current evaluation procedure.

## 5. Conclusion

The baseline achieved 75% overall accuracy and an 85% execution rate on the 20-question evaluation dataset.

The primary weaknesses identified were schema understanding, JOIN generation, and output formatting.

These findings motivate the next experimental phase: implementing Schema RAG to retrieve relevant tables, columns, and relationships instead of providing the complete database schema for every question.

## 6. Next Phase

**Week 2 — Schema Retrieval Augmented Generation**

- Build schema descriptions and embeddings.
- Retrieve relevant tables and columns based on the user question.
- Include relevant foreign-key relationships.
- Compare the RAG-based approach against the Week 1 baseline.
- Measure accuracy, execution rate, and prompt size.
## 7. Revised Baseline — Question Set v2

The evaluation dataset was revised to correct two inconsistencies:

- Q16: Removed an unrequested sorting requirement from the reference SQL.
- Q18: Explicitly specified the expected two-digit month format (01–12).

The model and generation configuration were kept unchanged.

### Results

| Metric | Result |
|---|---:|
| Total questions | 20 |
| Successfully executed | 17 |
| Execution rate | 85.00% |
| Correct answers | 17 |
| Overall accuracy | 85.00% |

### Difficulty-wise Performance

| Difficulty | Correct | Accuracy |
|---|---:|---:|
| Easy | 6/6 | 100.00% |
| Medium | 6/8 | 75.00% |
| Hard | 5/6 | 83.33% |

**Observation:** Easy questions achieved 100% accuracy. Medium questions remain the weakest category at 75%. The system still has three execution failures, indicating that SQL generation and schema understanding need improvement.

Question set v2: Removed an unrequested ORDER BY from Q16 and specified the month format in Q18.

This revised evaluation is the official Week 1 baseline. The original v1 results are retained for historical comparison.



## Week 2 – Schema Retrieval and Relationship Expansion

### Work Completed

**1. Semantic Table Retrieval**
- Integrated Ollama embeddings using the `nomic-embed-text` model.
- Converted the Chinook database table descriptions into embedding vectors.
- Converted natural-language questions into embedding vectors.
- Used cosine similarity (dot product of normalized vectors) to rank tables by relevance.
- Implemented `retrieve_tables()` to dynamically retrieve the top K relevant tables.

**2. Relationship Graph Construction**
- Used the foreign-key relationships extracted from the Chinook SQLite database.
- Constructed a bidirectional graph containing tables and their corresponding relationship columns.
- Stored the relationship information in `data/relations.json`.

**3. BFS-Based Relationship Expansion**
- Implemented Breadth-First Search (BFS) to identify paths between retrieved tables.
- Implemented `expand_tables()` to include intermediate tables required to connect initially retrieved tables.
- Integrated semantic retrieval with graph-based expansion.

### Experiment / Test

Test question:

"Which artists generated the highest sales revenue?"

Initial semantic retrieval (K=3):
- Artists
- Album
- Customer

After relationship expansion:
- Artists
- Album
- Track
- InvoiceLine
- Invoice
- Customer

The experiment demonstrated that semantic retrieval and relationship-based expansion can work together to identify connected database tables.

### Current Limitations

- Relationship expansion may introduce unnecessary tables because the current implementation connects every pair of initially retrieved tables.
- The current implementation identifies table paths but does not yet generate SQL JOIN conditions.
- Retrieval and expansion have been tested independently as a combined pipeline, but have not yet been evaluated across the complete 20-question dataset.

### Next Steps

1. Improve relationship expansion to reduce unnecessary tables.
2. Preserve relationship metadata when identifying paths.
3. Generate JOIN conditions from foreign-key relationships.
4. Integrate the expanded schema into the LLM prompt.
5. Evaluate the complete Schema RAG pipeline against the Week 1 baseline.

## 8. Retriever Scalability Evaluation

A separate experiment evaluated the retriever against an expanded schema pool of 39 tables instead of the original 11-table Chinook schema.

### Results

| Metric | 11-table pool | 39-table pool |
|---|---:|---:|
| Recall before BFS | 95% | 85% |
| Recall after BFS | 100% | 85% |
| Average tables before BFS | 5.00 | 5.00 |
| Average tables after BFS | 6.05 | 5.40 |

### Missed Questions in the 39-table Pool

Three questions remained incomplete after retrieval and BFS expansion:

- **Q15:** Customer was retrieved, but Invoice was missed. Semantically similar customer tables from other schemas competed with the required tables.
- **Q16:** BFS successfully added Invoice, but Genre remained missing.
- **Q19:** Genre and Track were retrieved, but InvoiceLine remained missing after BFS expansion.

### Observations

1. Retrieval recall decreased from 95% to 85% before BFS when the schema pool increased from 11 to 39 tables.
2. BFS improved recall from 85% to 100% in the original 11-table pool.
3. BFS did not improve recall in the 39-table experiment.
4. Additional semantically similar tables make it harder for the retriever to identify the correct tables.
5. BFS can add connecting tables when the required relationships are represented in the graph, but it cannot reliably recover every semantically missed table.

This experiment demonstrates that retrieval becomes more challenging as the schema pool grows.

## 9. Overall Conclusion

Week 2 demonstrated two important results.

**Prompt efficiency:** The RAG-based Text-to-SQL system maintained the Week 1 accuracy of 85% while reducing average prompt tokens by approximately 30.1%.

**Retrieval scalability:** The retriever achieved 100% recall after BFS on the original 11-table schema pool, but recall fell to 85% on the expanded 39-table pool.

These findings show that schema RAG can reduce prompt size without sacrificing accuracy on the original Chinook evaluation. However, retrieval quality becomes a challenge when the schema contains more tables with similar names and meanings.

The next improvement should focus on retrieval quality in larger schema pools rather than changing the already evaluated baseline.

**Week 2 status:** Core RAG implementation, evaluation, baseline comparison, and scalability experiment completed.

## Week 3 — Day 2: Safety Evaluation & Retry Loop Draft
- **Safety Suite (`data/safety_questions.json` -> `results/week3_safety_results.json`):**
  - 0/9 destructive queries executed (`validate_sql` blocked 7/9 directly; `qwen-coder` sanitized 2/9 into read-only `SELECT`s; 1/1 benign `'Delete'`/`'Drop'` filter passed without false positive).
- **Retry Loop Draft (`agent/pipeline.py` -> `repair_sql` + `max_retries=2`):**
  - Smoke-tested on Week 2's 3 `execution_error` failures (`Q9`, `Q12`, `Q17`):
    - **Q12:** Recovered on Attempt 2 (`[('Iron Maiden', 21)]`), bringing projected accuracy to **18/20 (90%)**.
    - **Q9 (`no such column: T2.Total`):** Persisted across 3 attempts (needs explicit column-ownership diagnostics).
    - **Q17 (`no such column: i.AlbumId`):** Persisted across 3 attempts (needs explicit FK join path hints).
  # Week 3 — Self-Correction, Foreign Key Hints & Ablation Results

**Model & Setup:** `qwen-coder` (`Qwen2.5-Coder-3B-Instruct`, Q4_K_M, temperature 0)  
**Dataset:** 20 Chinook SQLite questions (`data/chinook_questions.json`), 11-table pool (`chinook.db`)  
**Retry Budget:** `max_retries=2` (up to 3 total attempts: 1 initial + 2 repairs)

---

## 1. What Was Built (Day 3)
* **Foreign Key Join Hints (`get_fk_hints`):** Wired into `agent/pipeline.py` to inject explicit foreign key relationships into `generate_sql` and `repair_sql` for the expanded tables. Fixed the multi-hop join hallucination on Q17 (`Album -> Track -> InvoiceLine` instead of `al.AlbumId = i.AlbumId`).
* **Column & Alias Diagnostic (`diagnose_column_error`):** Built with `sqlglot` + SQLite schema lookups to detect alias/table ownership mismatches (e.g., `no such column: X.Y`) and return targeted repair hints showing which table actually owns the column.
* **Experiment Tracking (`eval/run_eval.py`):** Added `use_fk_hints`, `use_col_check`, `max_retries`, and `attempts` logging. Updated `RUN_NAME` so each ablation writes its own `*_results.json` and `*_summary.txt` in `results/`. Run via `python -m eval.run_eval`.

---

## 2. Experiment Results (11-Table Pool)

| Experiment | Run Name | Flags | Exec Rate | Accuracy | Easy | Med | Hard | Avg Tokens | Avg Chars | Failures |
|---|---|---|---|---|---|---|---|---|---|---|
| **B** | `rag_pool11_k5_bfs_nofk_nocol_r2` | `fk=False, col=False` | 90.0% (18/20) | **90.0% (18/20)** | **6/6** | 7/8 | 5/6 | **771.2** | **2690.6** | `2 exec_err` |
| **C** | `rag_pool11_k5_bfs_fk_nocol_r2` | `fk=True, col=False` | 90.0% (18/20) | 80.0% (16/20) | 4/6 | 7/8 | 5/6 | 843.3 | 2982.2 | `2 exec_err, 2 wrong_res` |
| **D** | `rag_pool11_k5_bfs_fk_col_r2` | `fk=True, col=True` | 90.0% (18/20) | 80.0% (16/20) | 4/6 | 7/8 | 5/6 | 852.4 | 3014.7 | `2 exec_err, 2 wrong_res` |

* **Retrieval Recall:** `20/20 (100%)` across all three runs (`avg 6.05` tables sent).
* **Retry Budget Check:** Tested `max_retries=3` (4 total attempts) on Q17—it remained stuck on the exact same error (`il.CustomerId`) and burned ~830 extra tokens (`2350 -> 3179`). Kept `max_retries=2`.

---

## 3. Key Findings & Failure Analysis

### Why B (`nofk_nocol`) Beat C and D
Always-on FK hints in `generate_sql` caused the 3B model to **over-join** on simple single-table questions—treating the listed foreign keys like a checklist of tables it had to include:

* **Q2 (Easy — `wrong_result` in C/D, passed in B):** Asked for music genre names. Joined `Genre -> Track` and selected `DISTINCT T2.Name` (returned track names instead of 25 genres).
* **Q5 (Easy — `wrong_result` in C/D, passed in B):** Asked for employees with title `'Sales Support Agent'`. Joined `Employee -> Customer` and selected `T2.FirstName, T2.LastName` (returned all 59 customers instead of 3 employees).
* **Q8 (Medium — `execution_error` in C/D, passed in B):** Only needed `Invoice`, but joined `Customer` and `InvoiceLine`, then threw `no such column: T3.BillingCountry`.

### Where FK Hints & Diagnostics Actually Helped
* **Q9 (Medium):** Went from `execution_error` (`no such column: T2.Total`, `attempts: 3`) in B to an **Attempt 1 pass** (`481.45`) in D.
* **Q12 (Medium):** Went from `attempts: 2` in B to an **Attempt 1 pass** (`Iron Maiden, 21`) in D.
* **Q17 (Hard):** `diagnose_column_error` resolved `a.Name -> JOIN Artists ar` and `ar.Name`, but the query still failed with `no such column: il.CustomerId` because `Customer` sits in `expanded_tables` as a distractor.

---

## 4. Next Steps (Day 4 & 39-Table Pool)
1. **Decouple `fk_hints` from Attempt 1 (Day 4):** Keep `generate_sql` clean (no `fk_hints`, matching Experiment B) and only pass `fk_hints` + `diagnostic_hint` inside `repair_sql` when Attempt 1 throws a `sqlite3.Error`.
2. **Test `fk=False, col=True` ablation:** Verify that clean Attempt 1 + diagnostic repair preserves 6/6 on Easy while fixing Q9.
3. **Move to the 39-table distractor pool:** Once the 11-table prompting/repair loop is locked down, flip `"pool": "39"` in `eval/run_eval.py` (`chinook_distractor_40.db`) to evaluate the pipeline under distractor noise—where post-BFS recall was previously 85% (missing Q15, Q16, Q19).

# Week 3 (Day 4) — Repair-Only FK Hints & 39-Table Distractor Pool Scaling

**Model & Setup:** `qwen-coder` (`Qwen2.5-Coder-3B-Instruct`, Q4_K_M, temperature 0)  
**Datasets:** 20 Chinook SQLite questions (`data/chinook_questions.json`)  
- 11-table pool: `data/chinook.db`  
- 39-table distractor pool: `data/chinook_distractors_40.db` (Chinook + Northwind `nw_*` + Sakila `sakila_*`)  
**Retry Budget:** `max_retries=2` (up to 3 total attempts: 1 initial + 2 repairs)

---

## 1. What Changed (Day 4)
* **Decoupled `fk_hints` from Attempt 1 (`agent/pipeline.py`):** Kept `generate_sql()` clean by passing `fk_hints=""` on the initial generation pass. `fk_hints` and `diagnostic_hint` are now injected **only inside `repair_sql()`** when Attempt 1 throws a `sqlite3.Error`.
* **Expanded Evaluation to the 39-Table Pool (`eval/run_eval.py`):** Tested the locked-in repair-only pipeline against the 39-table distractor pool at `k=5` and `k=8`.

---

## 2. Experiment Results

### 11-Table Pool (Chinook) — Over-Joining Fix

| Run | Attempt 1 | Repair Loop | Search Recall | Avg Tokens | Exec Rate | Accuracy | Easy | Med | Hard | Failures |
|---|---|---|---|---|---|---|---|---|---|---|
| **B** (`nofk_nocol`) | Clean | Error only | 20/20 (100%) | 771.2 | 90.0% (18/20) | **90.0% (18/20)** | **6/6** | 7/8 | 5/6 | `2 exec_err` |
| **C** (`fk_nocol`) | `fk_hints` | `fk_hints` | 20/20 (100%) | 843.3 | 90.0% (18/20) | 80.0% (16/20) | 4/6 | 7/8 | 5/6 | `2 exec_err, 2 wrong_res` |
| **D** (`fk_col`) | `fk_hints` | `fk_hints + col` | 20/20 (100%) | 852.4 | 90.0% (18/20) | 80.0% (16/20) | 4/6 | 7/8 | 5/6 | `2 exec_err, 2 wrong_res` |
| **D (repair-only)** | **Clean** | **`fk_hints + col`** | **20/20 (100%)** | **759.8** | **95.0% (19/20)** | **90.0% (18/20)** | **6/6** | **7/8** | **5/6** | `1 wrong_res, 1 exec_err` |

### 39-Table Distractor Pool (`chinook_distractors_40.db`)

| Run | Pool | `k` | Search Recall | Avg Tables | Avg Tokens | Exec Rate | Accuracy | Easy | Med | Hard | Failures |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **39-table `k=5`** | 39 | 5 | 17/20 (85%) | 5.40 | **622.2** | 90.0% (18/20) | 70.0% (14/20) | 5/6 | 6/8 | 3/6 | `3 wrong_res, 2 missed_tbl, 1 exec_err` |
| **39-table `k=8`** | 39 | 8 | **20/20 (100%)** | 8.35 | 798.8 | **95.0% (19/20)** | **85.0% (17/20)** | 5/6 | **7/8** | **5/6** | `2 wrong_res, 1 exec_err` |

---

## 3. Key Findings & Failure Analysis

### 11-Table Repair-Only Win
* **Regressions removed:** Moving `fk_hints` out of Attempt 1 immediately fixed **Q2**, **Q5**, and **Q8**—bringing Easy back to **6/6 (100%)**.
* **Best efficiency:** Hit **95.0% execution (19/20)** and **90.0% accuracy (18/20)** at the lowest token cost (**759.8 avg tokens** vs. 771.2 in B and 852.4 in always-on D).
* **Remaining 11-table failures:**
  * **Q9 (`wrong_result` — fan-out join):** `diagnose_column_error` fixed `T2.Total -> T1.Total` so it now executes, but it kept `JOIN InvoiceLine AS T2 ON T1.InvoiceId = T2.InvoiceId`, duplicating rows and inflating `SUM(T1.Total)`.
  * **Q17 (`execution_error`):** Still loops on `JOIN Invoice i ON al.AlbumId = i.AlbumId` (`no such column: i.AlbumId`).

### 39-Table Distractor Pool (`k=5` vs. `k=8`)
* **Why `k=5` dropped to 70%:**
  * **Retrieval misses (`search_missed_table: 2`):** Distractors (`sakila_*`, `nw_*`) crowded out `Invoice` on **Q15** (model hallucinated `JOIN Orders o`) and `InvoiceLine` on **Q19** (model computed `SUM(t.UnitPrice)` from `Track`). **Q16** also missed `Genre` in retrieval though the model still solved it.
  * **Cross-DB wrong joins (`wrong_result: 3`):** On single-table queries where Chinook tables were already retrieved, distractor tables in the prompt pulled the model into empty cross-DB joins: **Q3** (`Customer JOIN sakila_country` -> `0` instead of `5`), **Q7** (`Customer JOIN nw_customers` -> `[]`), and **Q8** (`Invoice JOIN nw_customers` -> `[]`).
* **Why `k=8` jumped to 85% (+15%):**
  * Restored **20/20 (100%)** search recall (`search_missed_table: 0`), recovering **Q15** and **Q19** and lifting Hard from **3/6 (50%) → 5/6 (83.33%)**.
  * Avg prompt tokens rose from `622.2 -> 798.8` (`+176.6` vs. `k=5`, only `+39.0` more than the 11-table run's `759.8`).

---

## 4. Queued for Day 5
1. **Prevent cross-DB joins in the 39-table pool:** Filter `expanded_tables` to a single schema family (Chinook vs. `nw_*` vs. `sakila_*`) before building `schema_text` so distractors don't tempt the 3B model into empty joins.
2. **Fix Q17's multi-hop join loop:** Break the repeated `i.AlbumId` error across repair retries.
3. **Address Q9's fan-out join (11-table):** Prevent unnecessary `JOIN InvoiceLine` when querying `Invoice.Total`.

# Week 3 (Day 5) — Distractor Filtering & BFS Join-Path Diagnostics

**Model & Setup:** `qwen-coder` (`Qwen2.5-Coder-3B-Instruct`, Q4_K_M, temperature 0)  
**Datasets:** 20 Chinook SQLite questions (`data/chinook_questions.json`)  
- 11-table pool: `data/chinook.db`  
- 39-table distractor pool: `data/chinook_distractors_40.db` (Chinook + Northwind `nw_*` + Sakila `sakila_*`)  
**Retry Budget:** `max_retries=2` (up to 3 total attempts: 1 initial + 2 repairs)

---

## 1. What Changed (Day 5)
* **Disconnected-table filter (`agent/pipeline.py`):** Added a filter right after `expanded_tables` is computed (and before `get_relevant_schema()`), dropping tables without foreign-key edges in `relations.json` (`graph`):
  ```python
  expanded_tables = [t for t in expanded_tables if t in graph] or expanded_tables

### Week 4 (Day 6)
- **11-table pool (`k=5`):** **20/20** execution, **20/20** accuracy (no failures).
- **39-table pool (`k=8`):** **20/20** execution, **19/20** accuracy (only `Q7` missed: `sakila_country` outranked `Customer` on table-name embedding).
- **Key additions:**
  - Prefix-free `1 / rank²` FK connected-component filtering (`build_db_components` + `filter_to_best_component`).
  - `sqlglot` fan-out join diagnostic (`diagnose_fanout_join`) to catch unused joins in `SUM()` queries (fixed `Q9`).
  - `last_good` execution fallback so failed repair passes never overwrite working SQL.

