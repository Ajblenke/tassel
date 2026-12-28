# Problem Set 8: Markov Differential Equations, Symmetric Matrices, and Diagonalization

MATH 221, Fall 2026.
Posted 2026-11-26.
Due: 2026-12-04 17:00 Eastern on the course site.

Show all reasoning clearly.
Problems 1 and 2 follow MIT 18.06 Problem Set 8 (Strang §8.3 #12 and §6.4 #30); Problem 3 follows the MIT 18.06 Final Exam.

## Problem 1: Markov differential equation

Consider the continuous-time Markov system `du/dt = (A - I) u`, where `A = [[0.8, 0.3], [0.2, 0.7]]` is a Markov matrix and

```text
B = A - I = [[-0.2,  0.3],
             [ 0.2, -0.3]]
```

1. Explain why `A - I` always has eigenvalue `λ = 0` whenever the columns of `A` sum to `1`.
2. Find both eigenvalues and corresponding eigenvectors of `B = A - I`.
3. Write the general solution `u(t)` and find the steady state `u(infinity)` as `t -> infinity` in terms of the initial vector `u(0) = [u_1(0), u_2(0)]^T`.

## Problem 2: Diagonal entries of a symmetric matrix

Suppose `A` is an `n x n` real symmetric matrix with spectral factorization `A = Q Λ Q^T`, where `Q` is orthogonal (`Q^T Q = I`) and `Λ = diag(λ_1, ..., λ_n)` holds the real eigenvalues of `A` with largest eigenvalue `λ_max`.

1. Express the top-left diagonal entry `a_11 = e_1^T A e_1` in terms of the eigenvalues `λ_1, ..., λ_n` and the entries of the first row of `Q`.
2. Prove why no diagonal entry `a_11` (and in general no diagonal entry `a_ii`) can exceed `λ_max`.

## Problem 3: Subspace of matrices diagonalized by a fixed `S`

Let `S` be a fixed invertible `3 x 3` real matrix.
Define `V` to be the set of all `3 x 3` real matrices `A` that are diagonalized by `S`, meaning `S^-1 A S` is a diagonal matrix.

1. Prove that `V` is a subspace of the vector space of all `3 x 3` real matrices.
2. Give an explicit basis for `V` in terms of `S`, `S^-1`, and the diagonal indicator matrices `D_1 = diag(1, 0, 0)`, `D_2 = diag(0, 1, 0)`, and `D_3 = diag(0, 0, 1)`, and state `dim(V)`.

## AI policy (this assignment)

You may not use AI tools to solve Problem Set 8 questions or to write proofs.
You may use AI tools to review lecture concepts or check arithmetic you have already worked out yourself.
Add a short note at the top of your submission stating how you used any AI tool.
