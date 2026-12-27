from agentgauge.metrics import binary_metrics, bootstrap_ci
from agentgauge.textutil import find_citations, is_abstention, split_sentences, strip_citations, support_ratio


def test_citations():
    text = "The fee is ₹3,999 [kb-012]. It is remote [kb-011]."
    assert find_citations(text) == ["kb-012", "kb-011"]
    assert "[kb-" not in strip_citations(text)


def test_sentence_split_keeps_decimals_together():
    parts = split_sentences("It needs 1.5 to 2 hours each day. The fee is ₹3,999.")
    assert len(parts) == 2 and "1.5 to 2 hours" in parts[0]


def test_abstention_detection():
    assert is_abstention("I don't have that information in the knowledge base.")
    assert not is_abstention("The fee is ₹3,999.")


def test_support_ratio():
    source = "The BitElevate programme has a one-time fee of ₹3,999."
    assert support_ratio("The BitElevate fee is ₹3,999.", source) == 1.0
    assert support_ratio("Interns receive a monthly stipend.", source) < 0.5


def test_binary_metrics():
    m = binary_metrics([1, 1, 0, 0, 1], [1, 0, 0, 1, 1])
    assert (m["tp"], m["fp"], m["fn"], m["tn"]) == (2, 1, 1, 1)
    assert m["precision"] == m["recall"] == 0.6667


def test_bootstrap_interval_contains_the_point_estimate_and_is_reproducible():
    labels = [1, 0] * 50
    preds = [1, 0, 1, 1] * 25
    low, high = bootstrap_ci(labels, preds, "precision")
    assert low <= binary_metrics(labels, preds)["precision"] <= high
    assert bootstrap_ci(labels, preds, "precision") == [low, high]
