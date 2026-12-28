# Lecture Notes: Markov Systems, Symmetric Matrices, and Diagonalization

MATH 221, Fall 2026.
Week 12 to 13 review notes, posted 2026-11-24.

## 1. Eigenvalues and traces

For an `n x n` matrix `M`, the eigenvalues `λ_1, ..., λ_n` are the roots of `det(M - λI) = 0`.
Two fast checks always hold:

- `sum_i λ_i = trace(M)` (sum of diagonal entries).
- `prod_i λ_i = det(M)`.

In particular, `M` is singular if and only if `λ = 0` is an eigenvalue.

## 2. Continuous-time Markov systems `du/dt = (A - I)u`

A column Markov matrix `A` has non-negative entries and every column sums to `1`, so `1^T A = 1^T`.
Subtracting `I` gives `1^T (A - I) = 0^T`, meaning the rows of `A - I` add to the zero row.
Thus `(A - I)^T 1 = 0`, so `λ_1 = 0` is guaranteed to be an eigenvalue of `A - I`.
Moreover, `d/dt (1^T u(t)) = 1^T (A - I) u(t) = 0`, so the total mass `u_1(t) + ... + u_n(t)` is conserved for all `t >= 0`.
When all other eigenvalues have negative real part, the decaying modes `e^{λ_k t}` vanish as `t -> infinity`, leaving only the `λ_1 = 0` steady-state eigenvector scaled to preserve the initial sum.

## 3. Spectral theorem and quadratic forms

Every real symmetric matrix `A = A^T` has real eigenvalues and an orthonormal basis of eigenvectors, giving `A = Q Λ Q^T` with `Q^T Q = Q Q^T = I`.
Both the columns and the rows of an orthogonal matrix `Q` are unit vectors.
For any unit vector `x`, the quadratic form `x^T A x = (Q^T x)^T Λ (Q^T x) = sum_j λ_j y_j^2` is a convex combination of eigenvalues because `sum_j y_j^2 = ||Q^T x||^2 = ||x||^2 = 1`.
Choosing `x = e_i` isolates the diagonal entry `a_ii = e_i^T A e_i`, which immediately yields `λ_min <= a_ii <= λ_max`.

## 4. Similarity and diagonalization subspaces

If `S` is invertible, the map `Φ(Λ) = S Λ S^-1` is a linear bijection from the 3-dimensional space of `3 x 3` diagonal matrices onto the set of matrices diagonalized by `S`.
Linearity follows directly from `S (c_1 Λ_1 + c_2 Λ_2) S^-1 = c_1 (S Λ_1 S^-1) + c_2 (S Λ_2 S^-1)`.
The images of the standard diagonal basis `{D_1, D_2, D_3}` form a basis `{S D_1 S^-1, S D_2 S^-1, S D_3 S^-1}`.
