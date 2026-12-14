# PrediLoom

<img align="right" src="assets/brand/logo.svg" width="104" alt="PrediLoom logo" />

**Identify a target under a limited query budget.**

[![License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.12%2B-3776AB)](#quick-start)

[中文](README_zh.md) · [Quick start](#quick-start) · [Research status](RESEARCH_STATUS.md) · [Interfaces](docs/INTERFACES.md)

【The purpose of this repository is simply to house algorithms used in VisuReach—algorithms that have long since been thoroughly explored (such as SAT solvers and greedy algorithms)】

PrediLoom is a finite-domain identification algorithm for situations where the number of yes/no questions and interaction rounds is limited. Given a known candidate-attribute matrix, it searches for complementary predicate queries that narrow the candidate set, rather than optimizing each question in isolation. Questions may use a basic predicate or a positive OR of up to three predicates.

## How it works

```mermaid
flowchart LR
    M[Candidate attribute matrix] --> D[Design predicate batch]
    D --> A[Collect binary answers]
    A --> U[Update candidates or posterior]
    U --> Q{Budget remains?}
    Q -->|Yes| D
    Q -->|No| R[Return remaining candidates]
```

- **Query design:** single and compound predicates, greedy, joint and exhaustive search.
- **Budget-aware identification:** interaction rounds, adaptive planning and path costs.
- **Uncertainty:** unknown attributes, strict rule propagation and noisy-answer posterior updates.
- **Domain adapters:** capability filtering and offline visual evidence measurement, where their applicability conditions hold.

## Quick start

Python 3.12 or newer. The core, synthetic experiments, minimal example and core unit tests require only the Python standard library.

```sh
git clone https://github.com/AporiFell/PrediLoom.git
cd PrediLoom
python examples/minimal_identification.py
python -m unittest discover -s tests -v
```

Minimal identification example:

```python
from prediloom import Matrix, design, indices, remaining

matrix = Matrix(["A", "B"], [[0, 0], [1, 0], [0, 1]],
                ids=["obj0", "obj1", "obj2"])
batch = design(matrix, matrix.questions(3), 1, method="beam")
answer = 1  # Provided by an external binary-answer oracle.
candidates = [matrix.ids[i] for i in
              indices(remaining(matrix.all, batch.questions, [answer]))]
```

## Use cases and boundaries

PrediLoom is intended for finite closed candidate sets with meaningful, defined attributes and predicates. It is not an open-world object recognition system or physical identity proof. Known multi-result capability conditions should use direct filtering rather than an identification search. Cached evidence can be read directly; indistinguishable rows cannot be separated by the available predicates.

See [applicability analysis](docs/pl03/APPLICABILITY_BOUNDARY_REPORT.md) and [research status](RESEARCH_STATUS.md) for measured limitations.

## Research and source layout

| Entry | Purpose |
| --- | --- |
| [prediloom/](prediloom/) | Independent standard-library core |
| [pl02/](pl02/) | Joint queries, costs, constraints, budget and domain adapters |
| [pl03/](pl03/) | Offline evidence coverage and query-combination research |
| [examples/](examples/) · [tests/](tests/) | Minimal usage and regression tests |
| [docs/](docs/) · [RESEARCH_STATUS.md](RESEARCH_STATUS.md) | Mathematical model, interfaces, frozen conclusions |
| [scripts/](scripts/) · [config/](config/) · [results/](results/) | Reproduction tools, evaluation locks and historical outputs |

Optional plotting and offline vision experiments have separate dependencies; see the [detailed Chinese reproduction guide](README_zh.md) and [documentation index](docs/README.md). Keep historical evaluation locks and scores unchanged.

## Relationship to VisuReach

PrediLoom is independently reusable. The integrated CP04 research system combines [VisuReach](https://github.com/AporiFell/dsh-visureach), [EvidenWeft](https://github.com/AporiFell/EvidenWeft) and PrediLoom at pinned versions. [BM02 Preview 02](https://github.com/AporiFell/EvidenWeft-Archive/blob/e78cdabf09af45101ff4cc1f4b5b4337db8edf12/bm02/benchmark/BENCHMARK.md) evaluates that complete system; its results do not isolate PrediLoom's causal contribution or establish universal superiority.

**Reproducibility boundary:** BM02 non-tool elapsed times are reference-only because of network fluctuations and provider/host effects; tool wall time is separately measured but workload- and hardware-dependent. Performance metrics describe relative results under recorded conditions only. Model-side and hardware-side reproducibility, including cross-environment rankings, are not guaranteed. Algorithm-side reproducibility is supported for documented deterministic regression and fixed-request replay with matched inputs, versions, dependencies, configuration and state; this does not guarantee bitwise equivalence across environments. [Full reproducibility policy](https://github.com/AporiFell/EvidenWeft-Archive/blob/main/REPRODUCIBILITY.md).

## License

[MIT](LICENSE).

[Research branch registry](https://github.com/AporiFell/EvidenWeft-Archive/blob/main/BRANCH_REGISTRY.md) · [Brand assets](assets/brand/)
