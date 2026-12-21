"""Create an offline chart from six entirely synthetic sales rows.

From the repository root after installing agentviz-toolkit::

    python examples/quickstart.py --output artifacts/quickstart

The script prints compact JSON metadata. Open its ``html_path`` in a browser;
the self-contained chart includes Plotly and needs no server or provider key.
The six-row input is created in a temporary directory and is not published.
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from agentviz import ChartRequest, Visualizer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("artifacts/quickstart"))
    args = parser.parse_args(argv)

    with tempfile.TemporaryDirectory(prefix="agentviz-example-") as data_dir:
        data_path = Path(data_dir) / "data.csv"
        data_path.write_text(
            "date,region,units\n"
            "2026-01-01,North,12\n"
            "2026-01-01,South,8\n"
            "2026-01-02,North,15\n"
            "2026-01-02,South,11\n"
            "2026-01-03,North,13\n"
            "2026-01-03,South,9\n",
            encoding="utf-8",
        )
        visualizer = Visualizer(output_dir=args.output, allowed_roots=[data_path.parent])
        profile = visualizer.register(data_path, dataset_id="synthetic-sales")
        chart = visualizer.chart(
            profile.dataset_id,
            ChartRequest(
                chart_type="bar",
                x="region",
                y="units",
                aggregation="sum",
                max_points=20,
                title="Synthetic sales units by region",
            ),
        )
        print(json.dumps({"dataset_id": profile.dataset_id, **chart.tool_payload()}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
