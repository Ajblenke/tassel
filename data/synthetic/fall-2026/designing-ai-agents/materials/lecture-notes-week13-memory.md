# Week 13 notes: long-term memory

DATA 305, lecture of 2026-11-23.
Notes by Prof. Whitlock.

## Why agents need memory

A chat window forgets everything when it closes.
An agent that helps over weeks needs to keep facts, and keep them true when they change.

## Three kinds of memory

| Kind | Holds | Example |
| --- | --- | --- |
| Working | The current conversation | The last ten messages |
| Episodic | What happened before | "Last week we reviewed tool calling" |
| Semantic | Facts that stay true | "HW5 is due 2026-12-01" |

## The update step

Mem0 extracts facts from each new message, then compares each one with similar stored facts.
For each pair, the model says ADD, UPDATE, DELETE, or NOOP.
Graphiti keeps history instead of deleting: an old fact gets an `invalid_at` time.
Graphiti also says a newer date alone is not a contradiction.

## Provenance

Every fact should keep where it came from: the file, the version, and the quote.
Then the agent can answer "says who?" and can refuse to let a weak source override a strong one.

## Forgetting

MemoryBank uses a retention curve, `R = e^(-t/S)`.
`t` is the time since the fact was last recalled.
`S` is its strength, which grows each time it is recalled.

```python
import math

def retention(hours_since_recall: float, strength: float) -> float:
    return math.exp(-hours_since_recall / strength)
```

Deadlines should not decay: a due date is not less true because you have not thought about it.

## Key terms

- **Provenance**: the record of where a fact came from.
- **Supersede**: mark an old fact as replaced by a new one, and keep both.
- **Retention**: how likely a memory is to be kept, as a function of time and strength.
