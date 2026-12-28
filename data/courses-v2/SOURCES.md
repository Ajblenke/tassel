# Verifiable Real University Source Catalog (`data/courses-v2/`)

Compiled 2026-12-28 for the `data/courses-v2/` benchmark corpus (`clear/`, `vague/`, `footer-only/`, and `holdout/`).
Every problem statement, essay prompt, lecture summary, and canonical solution in `data/courses-v2/` is adapted from published open university courseware so each item can be checked directly against its source URL.
Course logistics (semester dates, instructor names, and Halvern College room numbers) are synthetic, matching the rest of the repository.

## MATH 221: Linear Algebra (`linear-algebra`)

Primary sources from MIT OpenCourseWare 18.06 (Spring 2010, Gilbert Strang):

- Problem Set 8 Solutions: https://ocw.mit.edu/courses/18-06-linear-algebra-spring-2010/6e0208c1241f197797f2757d680740c0_MIT18_06S10_pset8_s10_soln.pdf
- Final Exam Answers: https://ocw.mit.edu/courses/18-06-linear-algebra-spring-2010/45790724487e46dcc02f55d0fc092ab7_MIT18_06S10_Final_Answers.pdf

| File | Problem | Source Reference | Canonical Solution Summary |
| --- | --- | --- | --- |
| `materials/ps8-markov-and-symmetric.md` | Problem 1 (Markov differential equation `du/dt = (A - I)u`) | MIT 18.06 Spring 2010 PS8 #12 (Strang §8.3 #12) | Columns of `B = A - I = [[-0.2, 0.3], [0.2, -0.3]]` sum to `0`, so `(A - I)^T [1, 1]^T = 0` forces `λ_1 = 0`; the trace gives `λ_2 = -0.5`; eigenvectors are `[0.6, 0.4]^T` and `[1, -1]^T`, giving steady state `(u_1(0) + u_2(0)) [0.6, 0.4]^T` as `t -> infinity` (`[0.6, 0.4]^T` when `u(0)` sums to `1`). |
| `materials/ps8-markov-and-symmetric.md` | Problem 2 (Diagonal entries of symmetric `A = Q Λ Q^T`) | MIT 18.06 Spring 2010 PS8 #10 (Strang §6.4 #30) | Write `a_11 = e_1^T Q Λ Q^T e_1 = sum_j λ_j q_{1j}^2`; since row 1 of orthogonal `Q` has unit norm (`sum_j q_{1j}^2 = 1` with `q_{1j}^2 >= 0`), `a_11 <= λ_max sum_j q_{1j}^2 = λ_max`. |
| `materials/ps8-markov-and-symmetric.md` | Problem 3 (Subspace of 3x3 matrices diagonalized by fixed invertible `S`) | MIT 18.06 Spring 2010 Final Exam | The zero matrix satisfies `S^-1 0 S = 0`, and `S^-1 (c_1 A + c_2 B) S = c_1 Λ_A + c_2 Λ_B` is diagonal whenever `Λ_A, Λ_B` are diagonal, proving closure; `{S D_1 S^-1, S D_2 S^-1, S D_3 S^-1}` (with `D_i = e_i e_i^T`) is a basis of dimension `3`. |
| `materials/lecture-notes-eigenvalues-spectral.md` | Spectral theorem, Markov ODEs, and similarity review | MIT 18.06 Spring 2010 PS8 & Final Exam | Synthesizes characteristic polynomials, Markov column-sum invariants, orthogonal diagonalization `A = Q Λ Q^T`, and similarity conjugation `S^-1 A S`. |

## STAT 230: Probability and Statistics (`probability-and-statistics`)

Primary sources from MIT OpenCourseWare 18.05 (Spring 2022, Jeremy Orloff and Jonathan Bloom):

- Problem Set 2 Solutions: https://ocw.mit.edu/courses/18-05-introduction-to-probability-and-statistics-spring-2022/mit18_05_s22_pset02_sol.pdf
- Exam 1 Practice II Solutions: https://ocw.mit.edu/courses/18-05-introduction-to-probability-and-statistics-spring-2022/mit18_05_s22_prac_exam01b_sol.pdf

| File | Problem | Source Reference | Canonical Solution Summary |
| --- | --- | --- | --- |
| `materials/ps2-bayes-and-conditioning.md` | Problem 1 (Blue Taxi & jury count table) | MIT 18.05 Spring 2022 PS2 #2 | With `P(B) = 0.01`, `P(G) = 0.99`, `P(W=B \| B) = 0.99`, and `P(W=B \| G) = 0.02`, Bayes' theorem gives `P(B \| W=B) = 0.0099 / (0.0099 + 0.0198) = 1/3 ≈ 33.3%`; out of 10,000 cases, 99 of 297 blue-witness identifications are true blue taxis. |
| `materials/ps2-bayes-and-conditioning.md` | Problem 2 (Four Dice in a Drawer: 1 D4, 1 D6, 2 D8; `R = 3`) | MIT 18.05 Spring 2022 PS2 #4 | Priors `(1/4, 1/4, 1/2)` times likelihoods `(1/4, 1/6, 1/8)` yield joint probabilities `(1/16, 1/24, 1/16)` summing to `P(R=3) = 1/6`, so `P(S=4 \| R=3) = 3/8`, `P(S=6 \| R=3) = 1/4`, and `P(S=8 \| R=3) = 3/8` (tie between D4 and D8). |
| `materials/ps2-bayes-and-conditioning.md` | Problem 3 (Event algebra: `P(C) = 0.25, P(D) = 0.45, P(C ∩ D) = 0.10`) | MIT 18.05 Spring 2022 Exam 1 Practice II #2 | Because `D = (C ∩ D) ⊔ (C^c ∩ D)`, `P(C^c ∩ D) = P(D) - P(C ∩ D) = 0.45 - 0.10 = 0.35`, and `P(C ∪ D) = 0.25 + 0.45 - 0.10 = 0.60`. |
| `materials/lecture-notes-bayes-law-total-prob.md` | Bayes' theorem, Law of Total Probability, and base-rate review | MIT 18.05 Spring 2022 PS2 & Exam 1 Practice II | Covers event partitioning, conditional probability, Bayesian updating tables, and base-rate fallacies. |

## PHIL 240: Philosophy of Mind (`philosophy-of-mind`)

Primary sources from MIT OpenCourseWare 24.09 (Fall 2011, Alex Byrne):

- Assignments: https://ocw.mit.edu/courses/24-09-minds-and-machines-fall-2011/pages/assignments/
- Exams: https://ocw.mit.edu/courses/24-09-minds-and-machines-fall-2011/pages/exams/

| File | Prompt / Topic | Source Reference | Key Philosophical Checkpoints |
| --- | --- | --- | --- |
| `materials/papers-and-exam-prompts.md` | Paper 1 (Two Chinese Rooms: Giant Lookup Table vs. Compact Algorithm) | MIT 24.09 Fall 2011 First Paper | Reconstructs Searle's premises and conclusion against Strong AI and contrasts brute-force lookup ("Aunt Bubbles" / Aaronson) with a compact algorithmic program under the System and Robot replies. |
| `materials/papers-and-exam-prompts.md` | Paper 2 (Mental Content Externalism) | MIT 24.09 Fall 2011 Second Paper | Compares Putnam's Twin Earth semantic externalism, Burge's social externalism (arthritis case), and Clark & Chalmers' Extended Mind (Inga vs. Otto's notebook). |
| `materials/papers-and-exam-prompts.md` | Final Paper (Visual Qualia and Epiphenomenalism) | MIT 24.09 Fall 2011 Third Paper | Compares Tye ("Visual Qualia") with Jackson ("Epiphenomenal Qualia") and evaluates two objections from Jackson Section IV (evolutionary objection and problem of other minds / causal irrelevance). |
| `materials/lecture-notes-final-exam-review.md` | Final Exam Review (Five views, Knowledge Argument, Type-A to Type-F taxonomy) | MIT 24.09 Fall 2011 Final Exam | Reviews substance dualism, property dualism, behaviorism, identity theory, functionalism, Jackson's Knowledge Argument, and Chalmers' Type-A through Type-F positions. |

## DATA 305: Designing AI Agents (`designing-ai-agents`)

Primary sources for syllabus structure, reading list, late-day policy, and security/evaluation labs:

- Stanford CS224N (Natural Language Processing with Deep Learning): https://web.stanford.edu/class/cs224n/
- UC Berkeley CS294-280 (Advanced Large Language Model Agents, Spring 2025): https://rdi.berkeley.edu/adv-llm-agents/sp25

| File | Assignment / Topic | Source Reference | Key Course Checkpoints |
| --- | --- | --- | --- |
| `materials/syllabus.md` | Course structure, written+code split, 6 late days (individual vs. pooled final project), handwritten midterm | Stanford CS224N & UC Berkeley CS294-280 | Mirrors Stanford CS224N's 6 late-day pool and individual vs. group-project accounting alongside Berkeley CS294-280's agentic workflow, tool-calling, evaluation, and security topics. |
| `materials/hw4-prompt-injection-lab.md` | HW4: Prompt-Injection & Tool-Gate Lab (Python code + written threat-model analysis) | UC Berkeley CS294-280 (Spring 2025) | Combines a deterministic Python tool-gate implementation (Part A) with a written threat-model analysis comparing rule-of-two isolation, provenance headers, and classifiers (Part B). |
| `materials/hw5-memory-and-rag-response.md` | HW5: Memory Deduplication & Provenance Pipeline + ReAct/RAG/Toolformer Reading Response | Stanford CS224N & UC Berkeley CS294-280 | Pairs Python normalization, content hashing, and provenance-aware supersession code (Part A) with a written synthesis of ReAct, RAG, and Toolformer (Part B). |
| `materials/lecture-notes-agents-defenses.md` | Agentic workflows, ReAct, RAG, Toolformer, prompt-injection defense, and memory evaluation | Stanford CS224N & UC Berkeley CS294-280 | Covers tool calling, retrieval grounding, indirect prompt injection, search steering, and evaluation harness design. |

## ECON 210: Principles of Microeconomics (`holdout/fall-2026/microeconomics`)

Blind held-out course sourced from MIT OpenCourseWare 14.01 (Fall 2023, Jonathan Gruber):

- Problem Set 1: https://ocw.mit.edu/courses/14-01-principles-of-microeconomics-fall-2023/mit14_01_f23_pset1.pdf
- Problem Set 1 Solutions: https://ocw.mit.edu/courses/14-01-principles-of-microeconomics-fall-2023/mit14_01_f23_pset1sol.pdf
- Full Lecture Summaries: https://ocw.mit.edu/courses/14-01-principles-of-microeconomics-fall-2023/mit14_01_f23_full.pdf

| File | Problem / Topic | Source Reference | Canonical Solution Summary |
| --- | --- | --- | --- |
| `materials/ps1-consumer-choice.md` | Problem 1 (Can both goods be inferior? Can both be normal?) | MIT 14.01 Fall 2023 PS1 | Differentiating the binding budget constraint `p_x x + p_y y = I` with respect to income gives `p_x (dx/dI) + p_y (dy/dI) = 1 > 0`, so both goods cannot be inferior (`dx/dI < 0` and `dy/dI < 0` is impossible); yes, both goods can be normal (`dx/dI > 0` and `dy/dI > 0`). |
| `materials/ps1-consumer-choice.md` | Problem 2 (True/False: Ben's t-shirt demand independent of apple price implies zero substitution and income effects) | MIT 14.01 Fall 2023 PS1 | False: when the price of apples rises, the substitution effect increases t-shirt demand while the income effect decreases it; under preferences such as Cobb-Douglas, the two nonzero effects cancel exactly to zero. |
| `materials/ps1-consumer-choice.md` | Problem 3 (Ad-valorem tax `(1 + τ) p_x` on wine: budget constraint, price elasticity, Engel curve) | MIT 14.01 Fall 2023 PS1 | Tax raises the effective wine price to `(1 + τ) p_x`, rotating the budget constraint inward to `(1 + τ) p_x x + p_y y = I` with steeper slope `-(1 + τ) p_x / p_y`; elasticity measures `%Δx / %Δp_x` and the Engel curve traces optimal wine quantity `x*(I)` as income varies holding prices fixed. |
| `materials/lecture-notes-surplus-competition.md` | Exam Review: consumer/producer surplus, elasticity, short-run shutdown, long-run zero profit | MIT 14.01 Fall 2023 Lectures 8–9 (`mit14_01_f23_full.pdf`) | Covers surplus and tax deadweight loss as functions of elasticity, short-run competitive shutdown when `P < min AVC`, and long-run free-entry equilibrium with zero economic profit at `P = min ATC`. |
