"""Protocol wrapper only; reusable implementation lives under src/."""

from qaoa_circuit_opt.cli import main

if __name__ == "__main__":
    raise SystemExit(
        main(["hybrid", "configs/hybrid-synthetic.yaml", "--output", "artifacts/hybrid-toy"])
    )
