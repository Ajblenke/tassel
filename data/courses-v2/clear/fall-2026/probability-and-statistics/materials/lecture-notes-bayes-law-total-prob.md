# Lecture Notes: Event Algebra, Total Probability, and Bayes' Theorem

STAT 230, Fall 2026.
Exam 1 and Week 12 review sheet, posted 2026-11-24.

## 1. Set decompositions and inclusion-exclusion

For any two events `C` and `D`:

- `D` partitions into the disjoint union `(C ∩ D) ⊔ (C^c ∩ D)`, so `P(C^c ∩ D) = P(D) - P(C ∩ D)`.
- Inclusion-exclusion gives `P(C ∪ D) = P(C) + P(D) - P(C ∩ D)`.

## 2. Law of Total Probability and Bayes' theorem

If hypotheses `H_1, ..., H_k` partition the sample space, then for any observed data `D`:

- `P(D) = sum_i P(D | H_i) P(H_i)` (Law of Total Probability).
- `P(H_j | D) = [P(D | H_j) P(H_j)] / P(D)` (Bayes' theorem).

In tabular form, list each hypothesis with its prior `P(H_i)`, likelihood `P(D | H_i)`, and joint product `P(H_i ∩ D) = P(D | H_i) P(H_i)`.
Summing the joint column gives the normalizing constant `P(D)`, and dividing each joint entry by `P(D)` produces the posterior `P(H_i | D)`.

## 3. Base-rate intuition and natural-frequency tables

When an event is rare (small prior), even a small false-positive rate applied to the huge majority class can produce more false positives than true positives.
Converting probabilities into integer counts out of `10,000` trials makes the comparison transparent: count true positives against total positives without invoking formulas.
