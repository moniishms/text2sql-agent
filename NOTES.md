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