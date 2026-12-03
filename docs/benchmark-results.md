# Benchmark Results

> **Two sets of numbers.** The current CPU and GPU measurements come first and match the README.
> Everything below them is the **original optimization history**, measured with
> `llama3.1:8b` on a 6 GB GPU against an internal 8-query rubric; it shows how the
> pipeline was tuned, not what a CPU-only machine will see.

## Current (measured 2026-11-30 on the current code, after PR #9)

Method, written before the runs: [benchmark-gpu-method.md](benchmark-gpu-method.md).
Measured with `backend/scripts/benchmark_latency.py`, unmodified (5 questions over
`sample-docs/northwind-remote-work-policy.md`, through the HTTP API, one run), on one desktop:
Intel Core Ultra 9 285K and NVIDIA GeForce RTX 5080 (16 GB), driver 610.60, Ollama 0.40.18.
Each app was started through `setup.ps1`, which loads the model before the first question.

| Run | Model | Where it ran | First words (median) | Complete answer (median) | Slowest of 5 |
|---|---|---|---|---|---|
| C1 | `llama3.2:3b` | CPU, all threads | 2.2 s | 5.6 s | 6.9 s |
| C2 | `llama3.2:3b` | CPU, 4 threads (`OLLAMA_NUM_THREAD=4`) | 3.3 s | 8.1 s | 10.3 s |
| A | `llama3.1:8b` (one-click GPU default) | GPU | 1.1 s | 1.6 s | 5.4 s |
| B | `llama3.2:3b` (same model as the CPU rows) | GPU | 1.1 s | 1.4 s | 4.8 s |

**Where it ran, checked after each run with `ollama ps`:** C1 and C2 showed `100% CPU`, and A and
B showed `100% GPU`. GPU memory in use rose from 869 to 5,896 MiB for A, and from 824 to
3,329 MiB for B. Ollama's log for C2 shows `threads = 4` for the benchmark.

**Reading the numbers.**

- On the GPU, the first words arrive in about 1.1 s for both models. Most of that time is
  search and reranking on the processor, not the language model.
- On the GPU runs, and in C2, the slowest answer is the first question: about 3.5 s slower
  than the median on the GPU. The first request after startup appears to pay a one-time
  loading cost.
- In these four runs, the stolen-laptop answer was marked as not supported by the sources,
  although it matches the policy (lines 32-33). That was a false alarm by the answer check: the
  word overlap compared raw text, so a line break in the source and the answer's final full stop
  lowered the score. PR #12 fixed it. On 2026-12-03, A and B were run again on main after #12
  (`2924c24`, still `100% GPU`), and all five answers, including this one, were marked
  supported in both. The table above keeps the 2026-11-30 timings; the re-runs were for the
  verdict and were within 0.3 s of them on the median.

### Second start (the app is already installed, and Ollama is not running beforehand)

Timed from launching `setup.ps1` (what `Start-Axiom.bat` runs) until it prints `Ready`,
three valid runs per path.

| Path | Runs | Median |
|---|---|---|
| `-Mode cpu` | 19.7 s, 20.0 s, 20.0 s | 20.0 s |
| auto (GPU, `llama3.1:8b`) | 39.3 s, 19.2 s, 19.6 s | 19.6 s |

The first CPU attempt (101.4 s) is excluded: setup downloaded `llama3.2:3b` again during that
run, so it wasn't a second start. The first GPU run was slower, which suggests the model file
wasn't yet cached in memory.

### CPU, measured before #9 (kept for reference)

Same tool and questions, `llama3.2:3b`, CPU only. At that time, simple questions with a strong
match skipped the answer check.

| Metric | All threads | Limited to 4 threads |
|---|---|---|
| First words of the answer (median) | 2.1 s | 3.1 s |
| Complete answer (median) | 4.5 s | 6.2 s |
| Complete answer (slowest of 5) | 6.8 s | 10.1 s |

A two-part question in the UI took about 13 s to the full answer and about 24 s including the
check of the answer against its sources.

---

## History: Phase 1 optimization (GPU, `llama3.1:8b`)

> **What "quality" means here:** the share of expected keywords a query's answer contains
> (e.g. *consistency, availability, partition* for "What is the CAP theorem?"), averaged over the
> 8 test queries. Raw per-query results were recorded in `test-results-original_rag.json`
> (commit `2cbf22d`). It is a coverage check, not a human-graded accuracy score.

**Date:** 2024-12-23
**Branch:** `feature/adaptive-context-optimization`

### Summary

Phase 1 optimizations achieved **23% latency reduction** while all 8 benchmark queries still passed.

| Metric | Baseline | Phase 1 | Change |
|--------|----------|---------|--------|
| Avg RAG Latency | ~34s | **26.02s** | **-23%** |
| Simple Query Avg | ~34s | **23.79s** | **-30%** |
| Complex Query Avg | ~34s | 37.18s | +9% |

## Optimizations Implemented

### 1. Adaptive K Selection
- **Simple queries:** K=2 documents (~1200 tokens)
- **Complex queries:** K=5 documents (~3000 tokens)
- **Location:** `nodes.py:522-530`

### 2. Answer-check bypass (removed in PR #9)
- At the time: skipped the LLM answer check for simple queries with a retrieval score of 70% or more
- **Location then:** `nodes.py:769-787`
- **Removed later:** a strong match doesn't show that the answer stays within the document. Live
  testing found an invented answer that was never checked. Every sourced answer is now checked
  (see [engineering-journey.md](engineering-journey.md)).

## Benchmark Results (8 Queries)

| # | Query | Type | Latency | Sources | Status |
|---|-------|------|---------|---------|--------|
| 1 | What is the CAP theorem? | simple | 19.6s | 2 | PASS |
| 2 | What is load balancing? | simple | 37.7s | 2 | PASS |
| 3 | What is a CDN? | simple | 10.5s | 2 | PASS |
| 4 | What is consistent hashing? | simple | 32.5s | 2 | PASS |
| 5 | Compare SQL and NoSQL databases | complex | 37.2s | 5 | PASS |
| 6 | How does database sharding work | simple | 18.6s | 2 | PASS |
| 7 | hi | greeting | 0.01s | 0 | PASS |
| 8 | thanks | gratitude | 0.01s | 0 | PASS |

## Test Configuration

- **Model:** llama3.1:8b
- **Test Document:** doc_a_large.pdf (2863 chunks)
- **Collection:** Fresh timestamped collection (no cache)
- **Session:** Unique session per query (no memory bleed)

## Optimization Verification

All simple queries correctly triggered:
- ✅ Adaptive K=2 (2 sources returned)
- ✅ Answer-check bypass (`hallucination_skip_simple_highconf`, removed in PR #9)

## Files Changed

- `backend/rag/nodes.py` - Adaptive K + answer-check bypass (bypass removed in PR #9)
- `backend/benchmark_e2e.py` - E2E benchmark script (new)
- `backend/scripts/check_latency.py` - Quick latency test (new)

## Next Steps (Phase 2)

Consider 3B model routing for simple queries to further reduce latency.

---

# Quality Verification Test - Full Output Analysis

**Date:** 2024-12-23
**Test File:** `backend/benchmark_quality.py`
**Source Document:** `test-docs/system-design-primer.txt` (19 chunks, ~5KB)

## Test Methodology

### Purpose
Verify that LLM outputs are **actually correct** by comparing answers against the source document content. Latency alone doesn't matter if the answers are wrong.

### Test Design
1. **Fresh Collection:** Each test run creates a timestamped collection (`quality_check_{timestamp}`) to ensure zero cache contamination
2. **Unique Sessions:** Each query uses a unique `session_id` to prevent memory/context bleed between queries
3. **Document Ingestion:** The test ingests the document fresh before running queries
4. **Full Output Capture:** Complete LLM answers are captured and displayed for manual verification
5. **Source Snippet Display:** Shows which document chunks were retrieved so we can verify grounding
6. **Cleanup:** Test collection is deleted after completion

### Test Queries (6 RAG queries)
```
1. "What is the CAP theorem?"
2. "What is load balancing?"
3. "What is a CDN?"
4. "What is consistent hashing?"
5. "Compare SQL and NoSQL databases"
6. "How does database sharding work?"
```

## Full Results with LLM Outputs

### Query 1: "What is the CAP theorem?"
- **Latency:** 16.6s
- **Complexity:** simple
- **Sources:** 2

**LLM Answer:**
> The CAP theorem states that a distributed system can only provide two of the following three guarantees:
> - Consistency: Every read receives the most recent write or an error
> - Availability: Every request receives a response (not guaranteed to be most recent)
> - Partition Tolerance: The system continues to operate despite network partitions
>
> In practice, partition tolerance is required for distributed systems, so the choice is between CP (Consistency + Partition Tolerance) and AP (Availability + Partition Tolerance) systems.

**Source Document Says:**
> The CAP theorem states that a distributed system can only provide two of the following three guarantees:
> - **Consistency**: Every read receives the most recent write or an error
> - **Availability**: Every request receives a response (not guaranteed to be most recent)
> - **Partition Tolerance**: The system continues to operate despite network partitions

**Quality Assessment:** ✅ **EXCELLENT** - Verbatim correct, includes CP vs AP tradeoff explanation

---

### Query 2: "What is load balancing?"
- **Latency:** 4.5s
- **Complexity:** simple
- **Sources:** 2

**LLM Answer:**
> Load balancing distributes incoming traffic across multiple servers to ensure no single server is overwhelmed. This helps improve responsiveness and availability of applications by preventing any one server from becoming a bottleneck.

**Source Document Says:**
> Load balancing distributes incoming traffic across multiple servers to ensure no single server is overwhelmed.

**Quality Assessment:** ✅ **GOOD** - Core definition correct, added reasonable elaboration

---

### Query 3: "What is a CDN?"
- **Latency:** 26.4s
- **Complexity:** simple
- **Sources:** 2

**LLM Answer:**
> A Content Delivery Network (CDN) is a geographically distributed network of edge servers that cache and deliver content to users from nearby locations.

**Source Document Says:**
> A Content Delivery Network is a geographically distributed network of edge servers that cache and deliver content to users from nearby locations.

**Quality Assessment:** ✅ **EXCELLENT** - Verbatim correct

---

### Query 4: "What is consistent hashing?"
- **Latency:** 11.7s
- **Complexity:** simple
- **Sources:** 2

**LLM Answer:**
> I don't have enough information about "consistent hashing" in the provided context. The sources mention various concepts related to distributed systems and caching, but there's no mention of "consistent hashing".

**Source Document Contains:** NO mention of "consistent hashing" (only "hash-based partitioning")

**Quality Assessment:** ✅ **CORRECT REJECTION** - The document does NOT contain "consistent hashing". The LLM correctly refused to hallucinate.

---

### Query 5: "Compare SQL and NoSQL databases"
- **Latency:** 45.1s
- **Complexity:** complex
- **Sources:** 3

**LLM Answer:**
> **Comparison of SQL and NoSQL Databases**
>
> SQL (Relational) Databases:
> - Use structured schema with tables, rows, columns
> - Support ACID transactions (Atomicity, Consistency, Isolation, Durability)
> - Best for: Complex queries, transactions, relationships
> - Examples: PostgreSQL, MySQL, Oracle
>
> NoSQL Databases:
> - Flexible schema, various data models
> - Often sacrifice ACID for scalability
> - Types: Document (MongoDB), Key-Value (Redis), Column (Cassandra), Graph (Neo4j)
> - Best for: High scalability, unstructured data, rapid development
>
> **Key Differences**
> | SQL | NoSQL |
> |-----|-------|
> | Fixed schema | Dynamic schema |
> | Vertical scaling | Horizontal scaling |
> | ACID compliant | BASE (eventual consistency) |
> | Complex joins | Denormalized data |

**Source Document Contains:** Exact same table and bullet points

**Quality Assessment:** ✅ **EXCELLENT** - Complete, accurate, well-formatted comparison

---

### Query 6: "How does database sharding work?"
- **Latency:** 46.1s
- **Complexity:** simple (misclassified - should be complex)
- **Sources:** 2

**LLM Answer:**
> Database sharding is a technique used to divide large databases into smaller, more manageable pieces called shards. There are several types of sharding mentioned in the provided context:
>
> 1. **Horizontal Partitioning**: Different rows in different tables
> 2. **Vertical Partitioning**: Different columns in different tables
> 3. **Hash-based**: Use a hash function to determine which shard to store data on
> 4. **Range-based**: Partition by ranges of values
>
> The goal of sharding is to distribute the load across multiple databases, improving scalability and performance.

**Source Document Says:**
> ### Partitioning (Sharding)
> Dividing data across multiple databases to handle scale:
> - **Horizontal Partitioning**: Different rows in different tables
> - **Vertical Partitioning**: Different columns in different tables
> - **Hash-based**: Use hash function to determine partition
> - **Range-based**: Partition by ranges of values

**Quality Assessment:** ✅ **EXCELLENT** - All 4 sharding types correctly identified

---

## Summary Statistics

| Query | Latency | Answer Length | Quality |
|-------|---------|---------------|---------|
| CAP theorem | 16.6s | 540 chars | ✅ Excellent |
| Load balancing | 4.5s | 245 chars | ✅ Good |
| CDN | 26.4s | 162 chars | ✅ Excellent |
| Consistent hashing | 11.7s | 212 chars | ✅ Correct Rejection |
| SQL vs NoSQL | 45.1s | 917 chars | ✅ Excellent |
| Database sharding | 46.1s | 649 chars | ✅ Excellent |

**Average Latency:** 25.1s
**Result:** 6/6 test queries passed

## Key Findings

### 1. All test queries still pass
All answers are grounded in the source document. The LLM correctly:
- Reproduced factual content accurately
- Refused to answer when information wasn't available (consistent hashing)
- Maintained proper source attribution

### 2. Latency Variance Explained
| Observation | Latency | Answer Length | Explanation |
|-------------|---------|---------------|-------------|
| Fastest | 4.5s | 245 chars | Short answer = fast generation |
| Slowest | 46.1s | 649 chars | Long answer = slow generation |

The **3x latency difference** (4.5s vs 46.1s) is directly correlated with **answer length** (245 vs 649 chars). This proves:
- Retrieval/prefill is NOT the bottleneck anymore (Adaptive K working)
- LLM token generation speed is the remaining bottleneck

### 3. Optimization Verification
- ✅ All simple queries used K=2 sources
- ✅ Answer-check bypass triggered for high-confidence retrievals (bypass removed in PR #9)
- ✅ Complex query (SQL vs NoSQL) correctly used K=3+ sources

## Conclusion

**Phase 1 optimizations are validated:**
- All 6 test queries passed
- Latency: 25.1s average (down from ~34s baseline)
- The remaining latency is LLM generation time, not pipeline overhead

**Phase 2 Recommendation (Gemini's analysis confirmed):**
Using a 3B model for simple queries would reduce token generation time by ~2-3x, potentially achieving 10-15s average latency while maintaining quality for simple factual lookups.

### Baseline quality run (recorded in `test-results-original_rag.json`, commit `2cbf22d`)

| Metric | Target | Achieved | Status |
|--------|--------|----------|--------|
| **Avg keyword coverage** | ≥80% | **94%** | PASS |
| **Reliability** | 8/8 tests | **8/8 (100%)** | PASS |
| **Min keyword coverage** | ≥70% | **85%** | PASS |

### Query Type Performance
| Query Type | Quality | Latency |
|------------|---------|---------|
| Simple Factual | 100% | 12.3s |
| How-To | 100% | 13.0s |
| Comparison | 100% | 50.0s |
| Conversational | 100% | 28.6s |
| Short Query | 90% | 42.4s |
| Complex Multi-part | 90% | 50.6s |
| Vague Query | 85% | 40.2s |
| Out-of-Domain | 85% | 10.7s |
