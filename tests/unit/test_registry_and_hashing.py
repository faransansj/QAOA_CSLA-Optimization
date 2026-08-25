import pytest

from qaoa_circuit_opt import InvalidModelError, VariableRegistry, production_csla_manifest
from qaoa_circuit_opt.canonical import canonical_float, semantic_hash


def test_registry_names_indices_and_digest_are_deterministic() -> None:
    manifest = production_csla_manifest()
    first = VariableRegistry.from_manifest(manifest)
    second = VariableRegistry.from_manifest(manifest)

    assert first.names == second.names
    assert first.digest == second.digest
    assert first.names[:3] == (
        "cell::xor_00::option_00",
        "cell::xor_00::option_01",
        "cell::xor_01::option_00",
    )
    assert first.names[-1] == "insert::buffer_site_09"
    assert first.index(first.names[58]) == 58


def test_semantic_hash_ignores_mapping_order_and_normalizes_negative_zero() -> None:
    assert semantic_hash({"b": -0.0, "a": 1}) == semantic_hash({"a": 1, "b": 0.0})
    assert canonical_float(-0.0) == "0x0.0p+0"


def test_semantic_hash_rejects_mapping_keys_with_ambiguous_json_names() -> None:
    with pytest.raises(InvalidModelError, match="keys collide"):
        semantic_hash({1: "integer", "1": "string"})


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_semantic_data_is_rejected(value: float) -> None:
    with pytest.raises(InvalidModelError):
        semantic_hash({"value": value})
