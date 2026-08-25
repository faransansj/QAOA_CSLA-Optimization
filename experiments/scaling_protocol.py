"""Protocol wrapper only; reusable implementation lives under src/."""

from qaoa_circuit_opt.cli import main

if __name__ == "__main__":
    raise SystemExit(
        main(["scaling", "configs/scaling-synthetic.yaml", "--output", "artifacts/scaling-toy"])
    )
