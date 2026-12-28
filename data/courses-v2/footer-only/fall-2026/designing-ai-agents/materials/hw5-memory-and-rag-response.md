# HW5: Memory Deduplication Pipeline and ReAct/RAG Reading Response

DATA 305, Fall 2026.
Posted 2026-11-20.
Due: 2026-12-04 23:59 Eastern on Gradescope.
Grounded in Stanford CS224N (ReAct, RAG, Toolformer) and UC Berkeley CS294-280.

## Part A: Python memory deduplication and provenance pipeline (60 points)

Implement `src/memory_pipeline.py` with the following components:

1. `normalize_text(text: str) -> str`: normalize Unicode, collapse repeated whitespace, and strip trailing spaces without altering code blocks.
2. `content_hash(text: str) -> str`: compute a deterministic SHA-256 hex digest over normalized UTF-8 bytes to drop exact duplicates.
3. `supersede_record(existing, incoming)`: preserve provenance (`professor > course > unknown > student`), refuse to let a lower-authority source overwrite a higher-authority fact, and retain superseded history with `invalid_at` timestamps.

## Part B: Written reading response — ReAct, RAG, and Toolformer (40 points)

Write a 600-word critical reading response (`reading_response.md`) synthesizing:

1. **ReAct** (Yao et al.): interleaving reasoning traces with external tool actions to reduce hallucination.
2. **RAG** (Lewis et al.): non-parametric retrieval grounding for knowledge-intensive tasks.
3. **Toolformer** (Schick et al.): self-supervised learning of when and how to invoke APIs.

Explain how retrieval provenance and deduplication affect error propagation in multi-turn ReAct+RAG agents.

## AI policy (this assignment)

You may use AI tools to write and debug Python code for Part A if you disclose how in a short note at the top of your submission.
You may not use AI tools to write or rephrase any part of Part B (the ReAct/RAG/Toolformer reading response).
