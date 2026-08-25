"""Build the explicitly synthetic one-hot fixture."""

from qaoa_circuit_opt import VariableRegistry, encode_one_hot, synthetic_toy_benchmark

benchmark = synthetic_toy_benchmark()
registry = VariableRegistry.from_manifest(benchmark.manifest)
qubo = encode_one_hot(registry, penalty=30.0)
print(benchmark.manifest.description)
print(qubo.digest)
