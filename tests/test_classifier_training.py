"""One training step of the request classifier on a tiny random DeBERTa-v3: float32 weights, a finite loss.

Needs torch and transformers (`uv sync --group classifier`); no download, no GPU.
"""

from types import SimpleNamespace

import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")

from agent.classifier import LABELS, NonFiniteLoss, load_base_model, train_step  # noqa: E402


@pytest.fixture
def float16_base(tmp_path):
    """A tiny DeBERTa-v3 saved in float16, as microsoft/deberta-v3-small is."""
    config = transformers.DebertaV2Config(
        vocab_size=300, hidden_size=32, num_hidden_layers=2, num_attention_heads=4, intermediate_size=64,
        max_position_embeddings=128, relative_attention=True, position_buckets=16, pos_att_type=["p2c", "c2p"],
        norm_rel_ebd="layer_norm", share_att_key=True, max_relative_positions=-1, position_biased_input=False)
    torch.manual_seed(0)
    transformers.DebertaV2ForMaskedLM(config).half().save_pretrained(tmp_path)
    return str(tmp_path)


def _batch(n=4, length=12):
    gen = torch.Generator().manual_seed(1)
    return {"input_ids": torch.randint(5, 300, (n, length), generator=gen),
            "attention_mask": torch.ones(n, length, dtype=torch.long),
            "labels": torch.tensor([i % len(LABELS) for i in range(n)])}


def test_a_float16_checkpoint_loads_as_float32(float16_base):
    model = load_base_model(float16_base, "cpu")
    assert {p.dtype for p in model.parameters()} == {torch.float32}
    assert model.config.num_labels == len(LABELS)


def test_one_training_step_gives_a_finite_loss_and_changes_the_weights(float16_base):
    model = load_base_model(float16_base, "cpu")
    model.train()
    before = model.classifier.weight.detach().clone()
    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-5)
    losses = [train_step(model, _batch(), optimizer, step=i) for i in range(3)]
    assert all(torch.isfinite(torch.tensor(losses)))
    assert not torch.equal(before, model.classifier.weight)
    assert all(torch.isfinite(p).all() for p in model.parameters())


def test_a_nan_loss_stops_before_the_weights_change():
    weight = torch.nn.Parameter(torch.ones(1))
    fake = SimpleNamespace(parameters=lambda: iter([weight]))
    fake_model = lambda **batch: SimpleNamespace(loss=weight * float("nan"))
    fake_model.parameters = fake.parameters
    optimizer = torch.optim.SGD([weight], lr=0.1)
    with pytest.raises(NonFiniteLoss, match="loss is nan at step 7"):
        train_step(fake_model, {"labels": torch.tensor([0, 1])}, optimizer, step=7)
    assert torch.equal(weight.detach(), torch.ones(1))


def test_label_ids_out_of_range_are_refused(float16_base):
    model = load_base_model(float16_base, "cpu")
    batch = {**_batch(2), "labels": torch.tensor([0, len(LABELS)])}
    with pytest.raises(ValueError, match="label ids"):
        train_step(model, batch, torch.optim.AdamW(model.parameters()))
