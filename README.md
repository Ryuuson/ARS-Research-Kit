# ARS Research Kit v1.0

[简体中文](README.zh-CN.md) · [Installation & updates](docs/installation.md) · [Engine commands (中文)](执行说明.md) · [Third-party terms](NOTICE.md)

![Node.js 20+](https://img.shields.io/badge/Node.js-20%2B-317447) ![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-35668c) ![Storage SQLite](https://img.shields.io/badge/Storage-SQLite-35566b)

**A Codex research toolkit for IEEE-style engineering papers, with an emphasis on electronics, communications and signal processing.**

ARS Research Kit connects [ARS-Codex](https://github.com/Imbad0202/academic-research-skills-codex) workflows to 20 specialist skills. Its local engine records experiment inputs, code revisions and outputs, then links quantitative claims in a manuscript to metrics you can recompute.

> **What ships with the Kit?** The Git repository and npm package include the Kit entry skill, CLI, Python engine, installer and [dependency manifest](skills.lock.json). **Neither bundles the source of ARS-Codex or the 20 specialist skills.** A fresh `--full` or `--stats` installation fetches those components and shared resources from pinned commits in nine upstream repositories. Cloning, using the Skills CLI or running `--minimal` alone skips those downloads.

Suppose the abstract reports a **23.6%** reduction in bit error rate. If you reopen the candidate run, the Kit marks that number and its registered claim as stale. The baseline stays valid. The [worked example](#worked-example) reproduces this behavior in a few commands.

[IEEE workflows](#ieee-engineering-workflows) · [Installation](#installation) · [Architecture](#architecture) · [Skill catalog](#skill-catalog) · [Worked example](#worked-example) · [Maintenance](#maintenance)

## IEEE engineering workflows

Ten of the 20 specialist skills come from [IEEE Skills](https://github.com/CloudWave818/ieee-skills). This emphasis shapes the [default task mappings](ars.py) and [handoff instructions](SKILL.md). For example, `write`, `figure` and `review` recommend `ieee-writing`, `ieee-figure-table` and `ieee-reviewer`, respectively.

| Engineering task | Default skills | Expected handoff |
| --- | --- | --- |
| Project inventory and paper reading | `ieee-summarize`, `ieee-paper-reader` | Existing code, model assumptions and conditions for reproducing baselines |
| Experiment design and figures | `ieee-experiment`, `ieee-figure-table` | Controls, evaluation criteria, performance curves and tables for two-column layouts |
| Writing and typesetting | `ieee-writing`, `ieee-polishing`, `ieee-citation`, `ieee-latex` | Technical argument, consistent terminology, numbered citations and LaTeX layout |
| Review and revision | `ieee-reviewer`, `ieee-response` | Baseline fairness checks, evidence gaps and responses linked to manuscript changes |

For other venues, `ml` selects an ML writing specialist. The `science`, `panel` and `referee` mappings use the Nature writing, figure and review skills. This independent project has no IEEE affiliation. Check the target journal or conference requirements before submission.

## What the Kit adds

| Component | Responsibility | Implementation |
| --- | --- | --- |
| Kit entry | Select the scope, resume tracked work and read the appropriate skill instructions | [SKILL.md](SKILL.md) |
| Upstream ARS-Codex | Research, screening, experimentation, manuscript preparation, review and end-to-end workflows | [Pinned upstream suite](https://github.com/Imbad0202/academic-research-skills-codex/tree/39d047c8d671970c560029b7a4c8b69b75efc1ea/skills/academic-research-suite) |
| Specialist skills | Supply domain methods and output conventions for a specific task | [20 skills from eight other repositories](#skill-catalog) |
| Local engine | Order tasks, track revisions, execute scripts, check evidence and recompute metrics | [ars.py](ars.py) · [records.py](records.py) |
| Distribution | Register a CLI, install selected components and preserve locally modified copies | [Node entry](bin/cli.cjs) · [Python installer](install.py) · [Pinned sources](skills.lock.json) |

## Installation

Requires Node.js 20+, npm, Python 3.10+ and Git access to this private repository. The package is installed from a checkout. No npm registry account is required.

```sh
git clone https://github.com/Ryuuson/ARS-Research-Kit.git
cd ARS-Research-Kit
npm install --global .
ars-research-kit install --full
ars-research-kit doctor
```

The first command using `npm` registers the CLI. The next downloads the upstream skills and installs them, the Kit and a Python environment under `CODEX_HOME` (default `~/.codex`). Keep the checkout if npm links the global command to it. Open a new Codex session in your research directory and try:

> $ars-research-kit Initialize a full-mode project and inventory the existing materials. Do not run any experiments.

| Installation | Contents |
| --- | --- |
| `install --minimal` | Entry and engine only. No third-party downloads during setup. |
| `install --full` | Default. Adds ARS-Codex, 20 specialist skills, shared references and a Python environment. |
| `install --stats` | Full installation plus a separate statistics environment. Requires Python 3.12+. |

The installation profile controls available tools. Within a project, `lite` and `full` control task selection independently. A short editing request does not need a database.

## Architecture

```mermaid
flowchart TD
  A["Codex reads ars-research-kit / SKILL.md"]
  A -->|Full workflow| B["ARS-Codex · workflow rules"]
  A -->|Selected task| C["Specialist SKILL.md · 1 of 20"]
  A -->|Tracked work| D["ars.py · task graph and state"]
  CLI["ars-research-kit engine · terminal"] --> D
  D -->|next: eligible IDs and skill names| A
  D -->|Events and decisions| DB[(".research/research.db")]
  D -->|run · metric · source| R["records.py · execution and evidence checks"]
  R -->|Fresh working directory| W[".research/runs · code, output, log"]
  R -->|Read and verify| F["Project files · CSV, PDF, text"]
```

The arrows show calls and data access. **Codex** reads instructions and decides what to do. **Python** enforces the recorded dependencies and returns task IDs and suggested skill names. It never starts an agent just because a task is ready. **The terminal** can run these checks without a Codex conversation.

### What happens when you resume a project?

1. `status` loads the latest task revisions and recent decisions. `next` lists unfinished work whose prerequisites are complete.
2. Codex reads the selected specialist's instructions. For example, `plan` recommends `ieee-experiment` to define controls. A separate `experiment` task records the authorized run.
3. `run` stages declared inputs and checks the exit code and new outputs. External data goes through `import` and `accept`. A generic `done` cannot sign off an experiment, source, metric or claim.
4. `trace` follows both directions of the dependency graph. `engine check` rehashes registered files and fails if anything is incomplete. `status` and `next` use a faster metadata cache that can miss edits preserving timestamps and size.

### Skill catalog

Each link points to the exact upstream revision in the lockfile. The first ten mappings are available in both modes. The remaining ten appear by default in full mode only. Two shared resource directories and ARS-Codex itself are excluded from the count.

| Task type | Skill | Expected handoff |
| --- | --- | --- |
| `topic` | [clarify-research-idea](https://github.com/cpt13-g/clarify-research-idea/tree/1f8334d144b39f9fb029293d26e1dc16196212d2/.agents/skills/clarify-research-idea) | Falsifiable hypothesis and decision criteria |
| `summary` | [ieee-summarize](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-summarize) | Research brief linking code, experiments and drafts |
| `search` | [nature-academic-search](https://github.com/wp-a/nature-academic-search/tree/b1159bf4db385b066aa9c53130e6710c12d42a59/plugins/nature-academic-search/skills/nature-academic-search) | Search terms and records with stable identifiers |
| `note` | [deeppapernote](https://github.com/917Dhj/DeepPaperNote/tree/a4ed73cb7940a67c0c2a4e60022ffc798fe22fc3/skills/deeppapernote) | Replication notes and figure references for one paper |
| `verify` | [nature-ref-verifier](https://github.com/Yuan1z0825/nature-skills/tree/f8896bc3cd762aedb1cd5297174574ea9e36da18/skills/nature-ref-verifier) | Metadata discrepancies across reference sources |
| `plan` | [ieee-experiment](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-experiment) | Baselines, controls and evaluation protocol |
| `figure` | [ieee-figure-table](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-figure-table) | Engineering plots and two-column tables |
| `panel` | [nature-figure](https://github.com/Yuan1z0825/nature-skills/tree/f8896bc3cd762aedb1cd5297174574ea9e36da18/skills/nature-figure) | Multi-panel figures and plotting code |
| `write` | [ieee-writing](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-writing) | Engineering methods and results sections |
| `review` | [ieee-reviewer](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-reviewer) | Review of baseline fairness and technical claims |
| `read` | [ieee-paper-reader](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-paper-reader) | Model assumptions and reproduction conditions |
| `stats` | [statistical-analysis](https://github.com/K-Dense-AI/scientific-agent-skills/tree/e4e38c16181e688f379e7fbe287a9fae882b447d/skills/statistical-analysis) | Test assumptions, effect sizes and uncertainty |
| `ml` | [research-paper-writing](https://github.com/Master-cai/Research-Paper-Writing-Skills/tree/77e7c2c1ba06f7d71844873147665437a03aac1b/research-paper-writing) | ML contributions and experimental narrative |
| `science` | [nature-writing](https://github.com/Yuan1z0825/nature-skills/tree/f8896bc3cd762aedb1cd5297174574ea9e36da18/skills/nature-writing) | Scientific argument for a broad audience |
| `cite` | [ieee-citation](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-citation) | In-text citations mapped to bibliography entries |
| `referee` | [nature-reviewer](https://github.com/Yuan1z0825/nature-skills/tree/f8896bc3cd762aedb1cd5297174574ea9e36da18/skills/nature-reviewer) | Assessment of significance, evidence and limitations |
| `reply` | [ieee-response](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-response) | Point-by-point responses linked to revisions |
| `polish` | [ieee-polishing](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-polishing) | Technical English and terminology edits |
| `edit` | [anti-defensive-writing](https://github.com/Kiterlin/anti-defensive-writing/tree/f516147d017a3fe43ae99192cb89d8261b0c8679/skill/anti-defensive-writing) | Concise prose with necessary qualifications preserved |
| `latex` | [ieee-latex](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-latex) | IEEE LaTeX layout, equations and references |

These handoffs are workflow conventions. The engine checks registered files and relationships, leaving manuscript quality to reviewers. In `lite` mode, `next` returns at most two tasks. Use `next --include S1` for a one-off exception. This does not cap how many skills Codex can actually read.

**Choose the scope in your prompt**

- Literature comparison: `$ars-research-kit Use lite mode. Compare the three attached papers with page references. Do not search online or create a database.`
- Submission preparation: `$ars-research-kit Use full mode. Check the experiment controls and primary metric before plotting an IEEE two-column figure. Reuse the verified bibliography.`

## Worked example

In a fresh [example directory](examples/ber), run the following from the repository root. The script writes two **synthetic** rows. It does not simulate a wireless channel.

```sh
cd examples/ber
ars-research-kit init full
ars-research-kit engine task E1 experiment baseline --input compare.py --out baseline.csv
ars-research-kit engine task E2 experiment candidate --input compare.py --out candidate.csv
ars-research-kit engine run E1 baseline.json
ars-research-kit engine run E2 candidate.json
ars-research-kit engine metric M1 metric.json
ars-research-kit engine trace M1
```

At 15 dB the bit error rate goes from 0.1000 to 0.0764. The relative decrease is **23.6%**, or **2.36 percentage points** in absolute terms. [The metric definition](examples/ber/metric.json) selects the row, formula and manuscript locations. The trace identifies the underlying files, columns and run revisions.

### Invalidate a result

Continue in the same directory. Bind the percentage in the abstract to `{M1}`, then reopen the candidate experiment.

```sh
ars-research-kit engine task C1 claim "At 15 dB, BER fell by {M1}" --needs M1
ars-research-kit engine assess C1 verified --at Abstract --reason "Checked both synthetic rows at 15 dB"
ars-research-kit engine reopen E2 review
ars-research-kit engine check
ars-research-kit next
```

Here `engine check` **should exit with code 1**. The resulting states are summarized below.

| Record | State | Reason |
| --- | --- | --- |
| E1 baseline | `done` | Its inputs and run record are unchanged. |
| E2 candidate | `ready` | The run was explicitly reopened. |
| M1 relative drop | `stale` | E2 has a new revision. The previous 23.6% cannot be reused yet. |
| C1 abstract claim | `stale` | The claim depends directly on M1. |

`next` returns **E2 alone**. Rerun E2, recompute with `engine metric M1` and reassess C1. Even an identical numeric result has a new run revision. A figure must also declare its dependency on M1 to appear in this trace.

### Literature evidence

`source` matches a quotation on a specified PDF page or in a text file. `assess` requires a direct source or metric dependency. A draft alone cannot support a claim. Counterevidence recorded with `--against` blocks verification until explicitly addressed with `--resolve` and a rationale. A matching excerpt still requires scientific interpretation.

## Maintenance

| Command | Effect |
| --- | --- |
| `ars-research-kit doctor` | Compare installed content with this CLI package offline. |
| `ars-research-kit check` | Compare the installation with GitHub main without installing. |
| `ars-research-kit update` | Apply main's installer and locked components using the saved profile. |
| `ars-research-kit uninstall` | Preview which unchanged, managed skills can be archived. |

These commands manage Codex files. To update the npm CLI itself, follow [the upgrade guide](docs/installation.md). For a project check, use `ars-research-kit engine check`.

## Scope and data

Run only trusted code. Working directories provide no security sandbox. Review logs, copied inputs and raw outputs before sharing a project. External literature services may receive search terms. The engine follows registered links only. It cannot establish scientific validity, detect every unregistered number in a manuscript or prove that an experiment used every declared parameter.

[Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Distribution terms](NOTICE.md)
