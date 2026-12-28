# Lecture Notes: ReAct, RAG, Toolformer, and Agent Security

DATA 305, Fall 2026.
Weeks 12 to 13 synthesis notes, posted 2026-11-24.

## 1. Core agentic paradigms (CS224N & CS294-280)

- **ReAct**: alternates Thought, Action, and Observation steps so intermediate reasoning stays anchored to retrieved evidence.
- **RAG**: retrieves top-k passages from an external index at query time; improves factual freshness but introduces an indirect prompt-injection surface when untrusted documents enter the index.
- **Toolformer**: filters self-generated API calls by whether inserting the tool output reduces next-token loss on subsequent text.

## 2. Indirect prompt injection and defense-in-depth

When an agent both reads untrusted content and holds write or outbound network tools, injected instructions in retrieved documents can hijack tool calls (breaking the Rule of Two).
Practical defenses stack three layers:

1. **Tool gate**: deterministic code allow/ask/deny policy per agent; fails closed on unlisted tools.
2. **Provenance tracking**: labels every fact and file read by authority (`professor`, `course`, `unknown`, `student`) so untrusted copies cannot override authoritative syllabi.
3. **Human approval / guard screens**: pause before state-mutating actions and inspect untrusted inputs at intake time.

## 3. Memory deduplication and temporal supersession

Exact-duplicate detection hashes normalized text (SHA-256) before insertion.
When a newer trusted source updates a fact (for example, a deadline extension), retain the old record with `invalid_at` rather than deleting it, enabling full provenance audits.
