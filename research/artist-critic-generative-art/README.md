# Artist–Critic Agents for Human-Directed Generative Art

Jordan Pattee · Independent technical report · December 15, 2026

[Read the paper](paper/index.html) · [PDF](paper/paper.pdf) · [Citation](CITATION.cff)

| Directory | Contents |
| --- | --- |
| `paper/` | Report, LaTeX source, and comparison figures. |
| `data/` | 384 adaptive candidates and 13 earlier selections: exact jobs, input banks, decisions, 256px previews, export mapping, and audits. Start with `candidates.json` and `evidence/results.json`. |
| `src/` | Renderer and sampler snapshots associated with each job's recorded source version. |
| `protocol/` | Archived initial brief, example review packet, and controller source for inspection. |
| `scripts/` | Offline rendering, integrity/result checks, and paper build. |

## Reproduction

Python 3.11 was used. Create an isolated environment and install `requirements.txt`; no API credentials or agent service is required to render saved recipes.

```sh
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/verify.py
.venv/bin/python scripts/render.py --candidate C0160 --output /tmp/copper-C0160
```

The example generates a 2048px PNG and signal/height arrays, then checks its recorded image digest. Output directories must be new. `A-V03` exercises the earlier pipeline, which renders a 4096px master and 2048px companion and needs substantially more memory/storage. Five representative rerenders matched the archived PNG bytes: one per adaptive renderer version and one earlier selection; see `data/reproduction-checks.json`. Cross-platform byte identity is not guaranteed.

The 300-piece selection can be reconstructed from `selected` fields. Previews are reduced inspection copies; the full native-image/field archive and full agent conversations are not included. `data/release-scope.json` documents sanitization and scope. Numerical recipe values are preserved. Release checksums use SHA-512; legacy digest fields are omitted.

For the paper, install Pandoc and a TeX distribution with IEEEtran, then run `python scripts/build_paper.py`. This rebuilds the PDF and HTML without publishing.

The saved recipes provide deterministic replay. The paper describes the model-driven decisions that produced them; replay does not recreate agent deliberation or establish improved creativity. See [reuse terms](LICENSE.md).
