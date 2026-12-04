# Lecture notes: eigenvectors

MATH 221, lecture of 2026-11-17.
Notes by Prof. Sorensen.

## Definition

A nonzero vector `v` is an eigenvector of a square matrix `A` if `A v = λ v` for some number `λ`.
The number `λ` is the eigenvalue that goes with `v`.

## How to find them

1. Solve the characteristic equation `det(A - λI) = 0` for `λ`.
2. For each `λ`, solve `(A - λI) v = 0` for the nonzero `v`.

## Example

```text
A = [ 2  0 ]
    [ 0  3 ]
```

`det(A - λI) = (2 - λ)(3 - λ)`, so the eigenvalues are 2 and 3.
The eigenvectors are multiples of `e1` and `e2`.

## Checking with code

You may check arithmetic with code after you have done the work by hand.
Do not hand in code output as your answer.

```python
import numpy as np

A = np.array([[2.0, 1.0], [1.0, 2.0]])
values, vectors = np.linalg.eig(A)
print(values)   # [3. 1.]
```

## Facts to remember

| Fact | Why it matters |
| --- | --- |
| The eigenvalues of a triangular matrix are its diagonal entries | Saves computing a determinant |
| Eigenvectors for distinct eigenvalues are linearly independent | Leads to diagonalization next week |
| The sum of the eigenvalues is the trace | A quick check on your answer |
| The product of the eigenvalues is the determinant | Another quick check |

## Key terms

- **Eigenvalue**: a number `λ` with `A v = λ v` for some nonzero `v`.
- **Characteristic polynomial**: `det(A - λI)`, a polynomial in `λ`.
- **Eigenspace**: all solutions of `(A - λI) v = 0`, including the zero vector.
