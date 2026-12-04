"""Render the readiness findings as a Markdown report."""

from docflow.migration.checks import DATA_GAPS, FINDINGS, Params


def render(params: Params, counts: dict[str, int], examples: dict[str, list[str]]) -> str:
    lines = [
        f"# Migration readiness as of {params.cutover:%Y-%m-%d}",
        "",
        "ECC to S/4HANA conversion checks on the BPI 2019 log. Only events before the",
        f"cut-over count. Inactivity window: {params.inactive_months} months.",
        "",
    ]
    area = None
    for code, (code_area, description) in FINDINGS.items():
        if code_area != area:
            area = code_area
            lines += [
                f"## {area}",
                "",
                "| Finding | Count | Meaning | Examples |",
                "|---|---|---|---|",
            ]
        sample = ", ".join(examples.get(code, [])[:3]) or "none"
        lines.append(f"| `{code}` | {counts.get(code, 0):,} | {description} | {sample} |")
        next_area = None
        keys = list(FINDINGS)
        if keys.index(code) + 1 < len(keys):
            next_area = FINDINGS[keys[keys.index(code) + 1]][0]
        if next_area != area:
            lines.append("")
    lines += [
        "## Data gaps",
        "",
        "These fields are mandatory for Business Partner and CVI conversion but are not in",
        "the source log, so they cannot be checked here. In a real project each one is a",
        "data-collection task before cut-over:",
        "",
        *[f"- {gap}" for gap in DATA_GAPS],
        "",
    ]
    return "\n".join(lines)
