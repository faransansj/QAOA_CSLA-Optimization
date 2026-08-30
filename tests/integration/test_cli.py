import json
from pathlib import Path

import qaoa_circuit_opt.cli as cli
from qaoa_circuit_opt.cli import main

ROOT = Path(__file__).parents[2]


def test_cli_doctor_checks_local_stack_without_qpu_contact(capsys: object) -> None:
    assert main(["doctor"]) == 0
    payload = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert payload["config_parse"] is True
    assert payload["local_simulator"] == {"observed": 8, "ok": True, "shots": 8}
    assert payload["qpu_contacted"] is False


def test_cli_reports_exact_production_structure(capsys: object) -> None:
    assert main(["manifest", "production"]) == 0
    # pytest's capture fixture is intentionally treated through its public methods.
    output = capsys.readouterr().out  # type: ignore[attr-defined]
    payload = json.loads(output)
    assert payload["origin"] == "PRODUCTION"
    assert payload["variable_count"] == 109
    assert len(payload["registry_sha256"]) == 64


def test_cli_emits_a_conspicuous_synthetic_qubo(capsys: object) -> None:
    config = ROOT / "configs" / "toy-synthetic.yaml"
    assert main(["encode-one-hot", str(config)]) == 0
    output = capsys.readouterr().out  # type: ignore[attr-defined]
    payload = json.loads(output)
    assert payload["origin"] == "SYNTHETIC"
    assert "SYNTHETIC" in payload["notice"]
    assert payload["qubo"]["schema"] == "qco.sparse-qubo.v1"


def test_cli_builds_and_solves_serialized_toy_qubo(tmp_path: Path, capsys: object) -> None:
    config = ROOT / "configs" / "toy-synthetic.yaml"
    problem_dir = tmp_path / "problem"
    assert main(["build-qubo", "--config", str(config), "--output", str(problem_dir)]) == 0
    built = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    problem = Path(built["problem_path"])
    assert problem == problem_dir / "problem.json"

    assert main(["solve", "--problem", str(problem), "--solver", "exact"]) == 0
    exact = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert exact["solver"] == "exact"
    assert exact["best"]["energy"] == 0.0

    assert (
        main(
            [
                "solve",
                "--problem",
                str(problem),
                "--solver",
                "qaoa",
                "--backend",
                "statevector",
            ]
        )
        == 0
    )
    qaoa = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert qaoa["solver"] == "qaoa_statevector_mode"
    assert abs(qaoa["probability_mass"] - 1.0) < 1e-12


def test_cli_refuses_incomplete_production_data(capsys: object) -> None:
    config = ROOT / "configs" / "csla4-production-incomplete.yaml"
    assert main(["encode-one-hot", str(config)]) == 2
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    assert captured.out == ""
    assert "real NanGate" in captured.err


def test_cli_prepares_and_previews_only_synthetic_local_work(capsys: object) -> None:
    config = str(ROOT / "configs" / "toy-synthetic.yaml")
    assert main(["prepare", config, "--shots", "16"]) == 0
    prepared = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert prepared["origin"] == "SYNTHETIC"
    assert len(prepared["prepared_sha256"]) == 64

    assert main(["transpile-preview", config, "--shots", "16"]) == 0
    preview = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert preview["metrics"]["depth"] > 0
    assert preview["metrics"]["operation_counts"]["measure"] == 7


def test_cli_prepare_writes_complete_qpy_bundle(tmp_path: Path, capsys: object) -> None:
    config = str(ROOT / "configs" / "toy-synthetic.yaml")
    output = tmp_path / "prepared"
    assert main(["prepare", config, "--shots", "16", "--output", str(output)]) == 0
    payload = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert payload["artifact_directory"] == str(output)
    assert (output / "circuit.qpy").is_file()
    assert (output / "prepared.json").is_file()
    assert (output / "run-manifest.json").is_file()
    assert (output / "checksums.sha256").is_file()


def test_cli_consumes_exact_prepared_and_reviewed_preview_bundles(
    tmp_path: Path, capsys: object
) -> None:
    config = str(ROOT / "configs" / "toy-synthetic.yaml")
    prepared_dir = tmp_path / "prepared-chain"
    preview_dir = tmp_path / "preview-chain"
    assert main(["prepare", config, "--shots", "16", "--output", str(prepared_dir)]) == 0
    capsys.readouterr()  # type: ignore[attr-defined]

    assert (
        main(
            [
                "transpile-preview",
                "--prepared-bundle",
                str(prepared_dir),
                "--output",
                str(preview_dir),
            ]
        )
        == 0
    )
    preview = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert preview["artifact_directory"] == str(preview_dir)

    assert main(["submit", "--reviewed-preview", str(preview_dir)]) == 0
    dry_run = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert dry_run["preview_sha256"] == preview["preview_sha256"]
    assert dry_run["dry_run"] is True

    assert (
        main(
            [
                "submit",
                "--reviewed-preview",
                str(preview_dir),
                "--reviewed-preview-sha256",
                preview["preview_sha256"],
                "--confirm-hardware",
            ]
        )
        == 2
    )
    assert "requires --provider ibm" in capsys.readouterr().err  # type: ignore[attr-defined]


def test_cli_rejects_wrong_review_digest_before_provider_access(
    tmp_path: Path, capsys: object, monkeypatch: object
) -> None:
    config = str(ROOT / "configs" / "toy-synthetic.yaml")
    prepared_dir = tmp_path / "prepared"
    preview_dir = tmp_path / "preview"
    assert main(["prepare", config, "--output", str(prepared_dir)]) == 0
    capsys.readouterr()  # type: ignore[attr-defined]
    assert (
        main(
            [
                "transpile-preview",
                "--prepared-bundle",
                str(prepared_dir),
                "--output",
                str(preview_dir),
            ]
        )
        == 0
    )
    capsys.readouterr()  # type: ignore[attr-defined]

    def forbidden_adapter(*args: object, **kwargs: object) -> object:
        raise AssertionError("provider must not be accessed before digest validation")

    monkeypatch.setattr(cli, "_adapter", forbidden_adapter)  # type: ignore[attr-defined]
    assert (
        main(
            [
                "submit",
                "--reviewed-preview",
                str(preview_dir),
                "--provider",
                "ibm",
                "--backend-name",
                "not-contacted",
                "--reviewed-preview-sha256",
                "0" * 64,
                "--confirm-hardware",
            ]
        )
        == 2
    )
    assert "before provider access" in capsys.readouterr().err  # type: ignore[attr-defined]


def test_cli_submit_is_dry_run_without_confirm_hardware(capsys: object) -> None:
    config = str(ROOT / "configs" / "toy-synthetic.yaml")
    assert main(["submit", config, "--shots", "16"]) == 0
    payload = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]

    assert payload["dry_run"] is True
    assert payload["submitted"] is False
    assert payload["job_id"] is None
    assert "--confirm-hardware" in payload["message"]


def test_cli_inspects_fake_backend_without_runtime_account(capsys: object) -> None:
    assert main(["backend-inspect", "--qubits", "7"]) == 0
    payload = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert payload["provider"] == "qiskit-generic-fake"
    assert payload["hardware"] is False


def test_cli_rejects_a_workflow_config_used_with_the_wrong_command(capsys: object) -> None:
    config = ROOT / "configs" / "scaling-synthetic.yaml"
    assert main(["direct", str(config)]) == 2
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    assert "does not match command" in captured.err


def test_cli_direct_scaling_and_hybrid_smoke(capsys: object) -> None:
    for command in ("direct", "scaling", "hybrid"):
        config = ROOT / "configs" / f"{command}-synthetic.yaml"
        assert main([command, str(config)]) == 0
        payload = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
        assert payload["workflow"] == command
        assert payload["origin"] == "SYNTHETIC"
        assert len(payload["bundle_sha256"]) == 64
        assert "result" in payload


def test_cli_hybrid_accepts_local_qaoa_proposal_protocol(capsys: object) -> None:
    config = ROOT / "configs" / "hybrid-qaoa-synthetic.yaml"
    assert main(["hybrid", str(config)]) == 0
    payload = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert [step["method"] for step in payload["result"]["steps"]] == ["exact", "qaoa"]


def test_cli_writes_and_verifies_checksum_bundle(tmp_path: Path, capsys: object) -> None:
    output = tmp_path / "run"
    config = ROOT / "configs" / "direct-synthetic.yaml"
    assert main(["direct", str(config), "--output", str(output)]) == 0
    created = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert created["artifact_directory"] == str(output)
    assert (output / "checksums.sha256").is_file()

    assert main(["bundle-verify", str(output)]) == 0
    verified = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert verified == {"bundle_sha256": created["bundle_sha256"], "valid": True}
