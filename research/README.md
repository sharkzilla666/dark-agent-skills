# Art Research

[All projects](../README.md)

## Artist–Critic Agents for Human-Directed Generative Art

[Project and reproduction guide](artist-critic-generative-art/) · [Paper](artist-critic-generative-art/paper/index.html) · [PDF](artist-critic-generative-art/paper/paper.pdf)

The December 15, 2026 technical report describes a human-directed copper-relief experiment. Its project folder contains the paper, saved recipes and review data, renderer snapshots, protocol material, requirements and offline replay tools.

Start with the project README to inspect the results or reproduce saved candidates in a dedicated environment. The offline scripts need no agent service or wallet. They replay saved decisions; they do not recreate model deliberation or establish an advantage in creativity. Full native archives and full conversations are outside the public release; see the project's release scope and reuse terms.

## Project layout

```text
artist-critic-generative-art/
  README.md          reproduction instructions
  requirements.txt   offline replay dependencies
  paper/             report, PDF, source and figures
  data/              reviewed recipes, previews and evidence
  src/               renderer snapshots
  protocol/          archived experiment protocol
  scripts/           rendering and verification tools
```

The published project path and research artifacts are preserved. Repository-wide release checks live in [CONTRIBUTING.md](../CONTRIBUTING.md).
