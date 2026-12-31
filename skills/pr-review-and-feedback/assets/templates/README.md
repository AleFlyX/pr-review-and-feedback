# Private record templates

Choose the smallest useful record. Adapt its language and headings to the project, omit unused sections and preserve material unknowns. Link evidence once. The root tracker holds next actions.

| Form | Use when | Keep it in |
| --- | --- | --- |
| [PR](pr.md) | A change needs continuity across sessions | `prs/<n>/README.md` |
| [Findings](findings.md) | Separate concerns need stable identities across revisions | `prs/<n>/findings.md` |
| [Review round](review-round.md) | New evidence changes the assessment | `prs/<n>/reviews/<round>-<head>.md` |
| [Issue](issue.md) | An independent failure needs reproduction and verification | `issues/<n>/README.md` |
| [Decision index](decision-index.md) | People need the current rule and its authority | `decisions/README.md` |
| [Short ADR](adr.md) | A durable choice needs its rationale preserved | `decisions/adr/<number>-<slug>.md` |
| [Topic](topic.md) | Several changes share a question or dependency | `topics/<slug>/README.md` |
| [Report](report.md) | A batch needs a dated snapshot | `reports/<date>-<scope>.md` |

Paths are relative to the records directory. Edit the local templates to customize future records. Keep real cases outside this folder. The upgrade tool uses `.review-templates.json` to compare installed defaults and revisions.
