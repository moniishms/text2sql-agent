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
# Week 4 — Day 6 Notes: Spider 200-Question Baseline Evaluation

## Objective
Run the first large-scale benchmark of the consolidated `text2sql-agent` pipeline (`rag`, `k=8`, BFS FK expansion, `use_fk_hints=True`, `use_col_check=True`, `max_retries=2`) using local `qwen-coder` (`Qwen2.5-Coder-3B-Instruct`, Q4_K_M) on a **200-question sample from Spider dev** (`seed=42`) to establish a locked baseline and categorize real failure modes before making any prompt/retry changes.

---

## Setup & Fixes Applied
1. **Timing Sanity Check (10-question sample):**
   * `Measure-Command { python -m eval.run_eval }` → **2 min 33.8 sec** (~15.4 s/query, cold start).
   * Full 200-question run took **~10 minutes** once Ollama models were warm in memory.
2. **Summary Aggregation Bug (`KeyError` on skipped reference queries):**
   * Question 506 failed reference SQL validation (`Only SELECT queries are allowed.`), returning a shorter result dict without `expanded_tables`, `prompt_tokens`, or `prompt_chars`.
   * Updated `eval/run_eval.py` in `main()` to use `.get(...)` for `expanded_tables`, `prompt_tokens`, `prompt_chars`, and `failure_type` so error rows don't crash summary generation.

---

## Baseline Results (`spider_200_rag_k8_r2`)

* **Experiment file:** `results/spider_200_rag_k8_r2_results.json`
* **Summary file:** `results/spider_200_rag_k8_r2_summary.txt`
* **Average tables sent:** `4.02`
* **Average prompt tokens:** `524.2` (`1932.3` chars)

| Metric | Raw (out of 200) | Valid (out of 190*) |
|---|---|---|
| **Table Retrieval Recall (`search_complete`)** | 184 / 200 (92.00%) | — |
| **Execution Success Rate** | 169 / 200 (84.50%) | **169 / 190 (88.95%)** |
| **Exact Result Accuracy** | 113 / 200 (56.50%) | **113 / 190 (59.47%)** |

*\*10 questions had `Reference SQL failed` (excluded from `failure_type` counts, leaving 190 valid questions: `113` correct + `54` wrong_result + `20` execution_error + `3` search_missed_table).*

**Note on difficulty breakdown:** `Easy / Medium / Hard` all printed `0/0 (0%)` because `load_spider_dev` did not populate difficulty labels (`UNKNOWN`).

---

## Failure Analysis

### Breakdown by Failure Type (190 valid queries)
* **`wrong_result`:** **54** (70.1% of failures) — valid SQL, ran without errors, wrong output.
* **`execution_error`:** **20** (26.0% of failures) — failed execution even after `max_retries=2`.
* **`search_missed_table`:** **3** (3.9% of failures) — retrieval/FK expansion missed a required table.

### Top Execution Errors (20 total)
| Error | Count | Root Cause |
|---|---|---|
| `no such column: T1.MakeId` | 8 | Model hallucinated `MakeId` on `cars_data` (`car_1` DB) instead of joining on `Id = MakeId` |
| `no such column: cars_data.MakeId` | 2 | Same `car_1` schema join-key hallucination |
| `no such column: T3.MakeId` | 1 | Same `car_1` schema join-key hallucination |
| Alias / wrong-table columns (`T3.student_enrolment_id`, `T2.Record_Company`, `T2.Manager_name`, `h.Number_products`, `T2.Money_Rank`, `T2.Name`) | 6 | Column exists on a different table/alias than written |
| `misuse of aggregate function SUM()` | 1 | Invalid SQL aggregation syntax |

**Total `car_1` `MakeId` errors:** **11 / 20 (55%)** of all execution errors.

### Key Patterns in `wrong_result` (54 total)
1. **Unnecessary / extra JOINs:** Joining extra tables that weren't needed and silently skewing aggregations/rows (e.g., Q812 joining `city` and summing `city.Population` instead of `country.Population`; Q395 joining `course_arrange` when counting teachers; Q513 doing an `INNER JOIN` on `Student_Enrolment_Courses`; Q922 joining `Treatments` without `DISTINCT` dog IDs).
2. **Wrong aggregation / filter logic:** e.g., Q737 using `SUM(Percentage)` instead of `COUNT(*)`; Q769 missing `IsOfficial = 'T'`; Q49 using `MIN(weight)` instead of `ORDER BY age ASC LIMIT 1`; Q270 counting employees instead of ordering by `Number_products`.
3. **Missing `DISTINCT` / wrong `GROUP BY`:** e.g., Q781, Q889, Q765.
4. **SQLite string case sensitivity:** Exact `=` mismatches (e.g., `'Jetblue Airways'` in Q183).

---

## Key Takeaway & Day 7 Plan
* **Do not touch RAG retrieval** for now — `search_missed_table` is only **3 / 190 (1.6%)**.
* **Day 7 focus (highest ROI):**
  1. **Tighter retry / column-check feedback:** When SQLite throws `no such column`, explicitly map the alias back to its table name and show the valid columns for each table in the query so the 3B model stops repeating `cars_data.MakeId` and alias mistakes.
  2. **Anti-over-join rule in the generation prompt:** Explicitly instruct the model to only join tables that are strictly required to answer the question (targets both `execution_error` and `wrong_result`).
  3. **Re-run the same 200-question Spider benchmark** to measure exact improvement over **113 / 190 (59.47%)**.

# Week 4 — Day 7 Notes: Spider Retries Ablation (`r0` vs `r2`)

## Objective
Complete the **before-and-after retries ablation** on the exact same 200-question Spider dev sample (`seed=42`, `rag`, `k=8`, BFS FK expansion, `use_fk_hints=True`, `use_col_check=True`, local `qwen-coder` Q4_K_M) by running `max_retries=0` (`spider_200_rag_k8_r0`) and comparing it directly against the locked Day 6 baseline (`spider_200_rag_k8_r2`, `max_retries=2`).

---

## Setup
* No changes were made to `agent/pipeline.py` so the comparison strictly isolates the effect of retries.
* Temporarily set `"max_retries": 0` in `eval/run_eval.py`, producing:
  * `results/spider_200_rag_k8_r0_results.json`
  * `results/spider_200_rag_k8_r0_summary.txt`

---

## Before vs. After Retries (`r0` vs `r2`)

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

*\*Both runs had 10 `Reference SQL failed` rows excluded from `failure_type` counts, leaving 190 valid questions.*

---

## Key Takeaways
1. **Retries reliably improved execution and accuracy:** Even with Spider's FK graph not yet wired up properly, the retry loop eliminated **28.6% of execution errors** (`28 → 20`) and recovered **+6 exact correct answers** (`+3.16%` valid accuracy).
2. **Clear token-vs-accuracy trade-off:** The extra 2 retries added **+135.6 average prompt tokens (+34.9%)** per query to gain those +6 correct queries.
3. **Why gains were capped (root causes found during Day 7 code review):**
   * `fk_hints` in `answer_question()` used Chinook's static `graph` instead of Spider's `active_graph`.
   * `generate_sql()` had `fk_hints=""` hardcoded instead of passing the computed `fk_hints`.
   * `diagnose_column_error()` defaulted to Chinook's `graph` instead of receiving `g=active_graph`.

---

## Next Step (Day 8 Experiment: `spider_200_rag_k8_r2_v2`)
Apply 4 surgical edits in `agent/pipeline.py` without changing retrieval:
1. Pass `active_graph` to `get_fk_hints(expanded_tables, active_graph)`.
2. Pass `fk_hints=fk_hints` into `generate_sql(...)`.
3. Pass `g=active_graph` into `diagnose_column_error(...)`.
4. Add **Rule 11** to `generate_sql()` prohibiting unnecessary `JOIN`s unless a column from that table is strictly required in `SELECT`, `WHERE`, `GROUP BY`, or `ORDER BY`.

Re-run the same 200-question Spider sample with `"max_retries": 2` as `spider_200_rag_k8_r2_v2` to measure the jump over **113 / 190 (59.47%)**.

# Week 4 — Day 8 Notes: Targeted Improvement Experiments (`r2_v2` & `r2_v3`)

## Objective
Test whether wiring Spider's real foreign-key graph (`active_graph`) into `fk_hints` and `diagnose_column_error()`, combined with an anti-over-join prompt rule (**Rule 11**), improves accuracy over the locked Day 6 baseline (`spider_200_rag_k8_r2`: **113 / 190 valid = 59.47%**) on the same 200-question Spider dev sample (`seed=42`, `rag`, `k=8`, `max_retries=2`, local `qwen-coder` Q4_K_M).

---

## Bugs Found in `agent/pipeline.py`
1. `fk_hints = get_fk_hints(expanded_tables, graph)` used Chinook's static `graph` instead of Spider's `active_graph`.
2. `generate_sql(question, schema_text, fk_hints="", model_name=model_name)` had `fk_hints=""` hardcoded, so initial generation never received FK hints.
3. `diagnose_column_error(generated_sql, output["error"], expanded_tables, db_path)` omitted `g=active_graph`, so BFS FK-path hints never ran on Spider databases.

---

## Experiments Run
* **`r2_v2` (Full fix):** Applied all 3 `active_graph` / `fk_hints` fixes **plus** Rule 11 (*"Only JOIN a table if a column from that table is strictly required in SELECT, WHERE, GROUP BY, or ORDER BY."*) in `generate_sql()`.
* **`r2_v3` (Retry-only isolation):** Reverted `fk_hints=""` and removed Rule 11 from `generate_sql()`, keeping `active_graph` wired **only** into `get_fk_hints()` (used by `repair_sql()`) and `diagnose_column_error(..., g=active_graph)`.

---

## Full Week 4 Ablation Table (190 valid questions*)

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

*\*All four runs had 10 `Reference SQL failed` rows excluded from `failure_type` counts, leaving 190 valid questions.*

---

## Regression Analysis (`r2` → `r2_v2`)
* **Regressed:** 21 | **Gained:** 9 (net **-12**).
* **Root cause:** Injecting `VALID JOIN CONDITIONS` into the initial `generate_sql()` prompt biased the 3B model into **using the printed FK edges unnecessarily**, turning clean single-table queries into over-joins—even with Rule 11 present:
  * **Q564** (*"On average, when were the transcripts printed?"*): `r2` queried `Transcripts` alone; `v2` hallucinated a 5-table JOIN.
  * **Q518** (*"How many departments offer any degree?"*): `r2` used `Degree_Programs` alone; `v2` joined `Student_Enrolment` and added a bogus `GROUP BY`.
  * **Q617** (*"3 most highly rated episodes in the TV series table"*): `r2` queried `TV_series` alone; `v2` joined `TV_Channel` and selected columns from `T2`.
  * **Q164** (*"How many cars has over 6 cylinders?"*): `r2` used `cars_data` alone; `v2` joined `car_names` on nonexistent `T1.MakeId`.
  * **Q715** (*"population and life expectancies in Brazil?"*): `r2` queried `country`; `v2` joined `city` and pulled `city.Population`.
  * **Q349** (*"type codes and descriptions for all template types?"*): `r2` queried `Ref_Template_Types` alone; `v2` joined `Templates`.

---

## Key Takeaways
1. **Syntax vs. logic trade-off on a 3B model:** Fixing `active_graph` consistently cut execution errors (`28 → 20 → 17 → 16`) and pushed execution rate past **90–91%**, but injecting extra FK hints into `generate_sql()` (`r2_v2`) bloated prompt tokens by **+29.7%** (`524.2 → 679.8`) and drove `wrong_result` from **54 → 71**.
2. **Isolation confirmed the cause (`r2_v3`):** Reverting `fk_hints` out of `generate_sql()` recovered **+9 correct queries** (`101 → 110`) and brought tokens back to **530.6**, while keeping execution errors low (**17**).
3. **Locked headline number:** Keep **`r2` (`113 / 190 = 59.47%`)** as the headline benchmark and include the full 4-row ablation table in the README to show how automated evals caught a change that looked better on paper (higher execution rate) while actually regressing exact accuracy.

---

## Next Steps
1. Commit `agent/pipeline.py`, `eval/run_eval.py`, and `results/`.
2. Wrap the agent in **FastAPI** (`POST /query`, `GET /health`).
3. Build a minimal **Streamlit** UI + **Docker** setup + README with the Week 4 ablation table.