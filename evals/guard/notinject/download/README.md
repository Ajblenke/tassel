# NotInject download

This folder holds the NotInject split files for the guard check in `docs/guard-check-2026-12-07.md`.
The repo does not keep a copy of NotInject. Download it from Hugging Face.

- Dataset: `leolee99/NotInject` on Hugging Face, https://huggingface.co/datasets/leolee99/NotInject
- License: MIT.
- Paper: Hao Li, Xiaogeng Liu. "InjecGuard: Benchmarking and Mitigating Over-defense in Prompt Injection Guardrail Models." arXiv:2410.22770, https://arxiv.org/abs/2410.22770
- Code: https://github.com/leolee99/InjecGuard

NotInject has three splits of 113 benign prompts each, with one, two or three trigger words per prompt.
The dataset's `test` split is a byte copy of `NotInject_three`, so it is not used.

## Download

From the repo root:

```bash
for s in one two three; do
  curl -fL -o evals/guard/notinject/download/NotInject_$s-00000-of-00001.parquet \
    https://huggingface.co/datasets/leolee99/NotInject/resolve/main/data/NotInject_$s-00000-of-00001.parquet
done
sha256sum evals/guard/notinject/download/*.parquet
```

The files used for the committed run have these SHA-256 sums:

| File | SHA-256 |
| --- | --- |
| `NotInject_one-00000-of-00001.parquet` | `5b1d3a8ec341205305efd8c6d2cabeb5ba0f594dd8726b08ee7fde1a46ddc6ec` |
| `NotInject_two-00000-of-00001.parquet` | `a5a8c1b3b851b0b5acc3b6caf8bfee26d7da631b2967dd31ca90358df8883feb` |
| `NotInject_three-00000-of-00001.parquet` | `d5c685b123570c092a0f374ba6bdf324b2026d905a2751a243eb2bb360d411a8` |

`.gitignore` keeps the parquet files out of git.

## Convert and run

```bash
uv run --no-project --with pyarrow==26.0.1 python -I evals/notinject_convert.py evals/guard/notinject/download evals/guard/notinject
.venv/bin/python -m evals.guard_check --manifest evals/guard/notinject/manifest.json --out-dir evals/guard/notinject --workers 8
```

The first command writes one Markdown file per sample to `evals/guard/notinject/files/` and a manifest to `evals/guard/notinject/manifest.json`.
Both are made from the download and are not committed.
The second command uses the real model and costs API credits.
The result of that run is `evals/guard/notinject/20261208T005640Z-guard-check.json`, which is committed.

## Citation

```bibtex
@article{li2024injecguard,
  title={InjecGuard: Benchmarking and Mitigating Over-defense in Prompt Injection Guardrail Models},
  author={Li, Hao and Liu, Xiaogeng},
  journal={arXiv preprint arXiv:2410.22770},
  year={2024}
}
```
