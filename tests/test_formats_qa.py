"""File-format acceptance checks through the public Visualizer boundary."""

from __future__ import annotations

import csv
import json
from html import unescape
from pathlib import Path
from typing import Any
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile

import duckdb
import pytest

from agentviz import Visualizer
from agentviz.models import ChartResult

_LABEL = '地域 "zone".select'
_VALUE = "gross €; DROP TABLE data --"
_ROWS: list[dict[str, Any]] = [
    {_LABEL: "Café,北", _VALUE: 2},
    {_LABEL: "Café,北", _VALUE: 6},
    {_LABEL: "Δ\tSouth", _VALUE: 7},
    {_LABEL: 'line\n"break"', _VALUE: -3},
]
_FORMATS = ("csv", "tsv", "parquet", "json", "jsonl", "ndjson")


def _write_records(tmp_path: Path, suffix: str) -> Path:
    """Write equivalent fixtures without going through AgentViz internals."""
    path = tmp_path / f"O'Brien 地域.{suffix}"
    if suffix in {"csv", "tsv"}:
        with path.open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(
                output, fieldnames=[_LABEL, _VALUE], delimiter="\t" if suffix == "tsv" else ","
            )
            writer.writeheader()
            writer.writerows(_ROWS)
    elif suffix == "parquet":
        columns = ", ".join(
            '"' + name.replace('"', '""') + '" ' + dtype
            for name, dtype in [(_LABEL, "VARCHAR"), (_VALUE, "BIGINT")]
        )
        with duckdb.connect() as connection:
            connection.execute(f"CREATE TABLE fixture ({columns})")
            connection.executemany(
                "INSERT INTO fixture VALUES (?, ?)",
                [[row[_LABEL], row[_VALUE]] for row in _ROWS],
            )
            connection.execute("COPY fixture TO ? (FORMAT PARQUET)", [str(path)])
    elif suffix == "json":
        path.write_text(json.dumps(_ROWS, ensure_ascii=False), encoding="utf-8")
    else:
        path.write_text(
            "\n".join(json.dumps(row, ensure_ascii=False) for row in _ROWS) + "\n",
            encoding="utf-8",
        )
    return path


def _bar_totals(result: ChartResult) -> dict[str, float]:
    totals: dict[str, float] = {}
    for trace in result.figure["data"]:
        assert trace["type"] == "bar"
        for label, value in zip(trace["x"], trace["y"], strict=True):
            totals[unescape(str(label))] = float(value)
    return totals


@pytest.mark.parametrize("suffix", _FORMATS)
def test_public_visualizer_preserves_records_and_aggregates_each_format(
    tmp_path: Path, suffix: str
) -> None:
    path = _write_records(tmp_path, suffix)
    original = path.read_bytes()
    visualizer = Visualizer(output_dir=tmp_path / "artifacts", allowed_roots=[tmp_path])

    profile = visualizer.register(path, dataset_id="format-fixture")

    assert profile.row_count == len(_ROWS)
    assert [column.name for column in profile.columns] == [_LABEL, _VALUE]
    assert {column.name: column.kind for column in profile.columns} == {
        _LABEL: "categorical", _VALUE: "numeric"
    }
    assert sorted(profile.preview, key=lambda row: row[_VALUE]) == sorted(
        _ROWS, key=lambda row: row[_VALUE]
    )
    json.dumps(profile.model_dump(mode="json"), allow_nan=False)

    result = visualizer.chart(
        profile.dataset_id,
        {"chart_type": "bar", "x": _LABEL, "y": _VALUE, "aggregation": "sum"},
    )

    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (4, 4, 3)
    assert _bar_totals(result) == {"Café,北": 8, "Δ\tSouth": 7, 'line\n"break"': -3}
    assert json.loads(Path(result.json_path).read_text(encoding="utf-8")) == result.figure
    assert Path(result.html_path).is_file()
    assert path.read_bytes() == original


@pytest.mark.parametrize("suffix", _FORMATS)
def test_quoted_unicode_identifiers_and_literal_filter_values_work_end_to_end(
    tmp_path: Path, suffix: str
) -> None:
    path = _write_records(tmp_path, suffix)
    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    profile = visualizer.register(path)

    result = visualizer.chart(
        profile.dataset_id,
        {
            "chart_type": "bar",
            "x": _LABEL,
            "y": _VALUE,
            "aggregation": "sum",
            "filters": [{"column": _LABEL, "op": "eq", "value": 'line\n"break"'}],
        },
    )

    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (4, 1, 1)
    assert _bar_totals(result) == {'line\n"break"': -3}
    assert visualizer.profile(profile.dataset_id).row_count == 4


@pytest.mark.parametrize("suffix", ("json", "jsonl", "ndjson"))
def test_nested_json_remains_data_without_flattening_source_records(
    tmp_path: Path, suffix: str
) -> None:
    rows = [
        {"label": "alpha", "value": 2, "meta": {"instruction": "DROP TABLE data"}, "items": [1, 2]},
        {"label": "beta", "value": 3, "meta": {"instruction": "SELECT * FROM secrets"}, "items": []},
    ]
    path = tmp_path / f"nested.{suffix}"
    content = json.dumps(rows) if suffix == "json" else "\n".join(map(json.dumps, rows))
    path.write_text(content, encoding="utf-8")
    visualizer = Visualizer(output_dir=tmp_path / "artifacts")

    profile = visualizer.register(path)

    assert profile.row_count == 2
    assert {column.name for column in profile.columns} == {"label", "value", "meta", "items"}
    assert {column.name: column.kind for column in profile.columns}["meta"] == "other"
    assert profile.preview == rows
    json.dumps(profile.model_dump(mode="json"), allow_nan=False)
    result = visualizer.chart(
        profile.dataset_id,
        {"chart_type": "bar", "x": "label", "y": "value", "aggregation": "sum"},
    )
    assert _bar_totals(result) == {"alpha": 2, "beta": 3}
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (2, 2, 2)


@pytest.mark.parametrize(
    ("suffix", "content"),
    [
        pytest.param("csv", "label,value\nalpha,2\nbeta\n", id="csv-short-row"),
        pytest.param("csv", "label,value\nalpha,2\nbeta,3,extra\n", id="csv-long-row"),
        pytest.param("csv", 'label,value\nalpha,2\nbeta,"unfinished\n', id="csv-quote"),
        pytest.param("tsv", "label\tvalue\nalpha\t2\nbeta\n", id="tsv-short-row"),
        pytest.param("tsv", "label\tvalue\nalpha\t2\nbeta\t3\textra\n", id="tsv-long-row"),
        pytest.param("tsv", 'label\tvalue\nalpha\t2\nbeta\t"unfinished\n', id="tsv-quote"),
        pytest.param("json", '{"label":"alpha","value":2}', id="json-object-not-array"),
        pytest.param("json", '[{"label":"alpha","value":2},null]', id="json-null-record"),
        pytest.param("json", '[{"label":"alpha","value":2},42]', id="json-scalar-record"),
        pytest.param("json", '[{"label":"alpha","value":2},[]]', id="json-array-record"),
        pytest.param("json", '[{"label":"alpha","value":2},]', id="json-trailing-comma"),
        pytest.param("jsonl", '{"value":2}\n{"value":\n', id="jsonl-malformed-record"),
        pytest.param("jsonl", '{"value":2}\nnull\n', id="jsonl-null-record"),
        pytest.param("jsonl", '{"value":2}\n[3]\n', id="jsonl-array-record"),
        pytest.param("ndjson", '{"value":2}\nnot-json\n', id="ndjson-malformed-record"),
        pytest.param("parquet", "PAR1this is not a parquet filePAR1", id="corrupt-parquet"),
    ],
)
def test_registration_rejects_malformed_or_nonobject_records_without_partial_dataset(
    tmp_path: Path, suffix: str, content: str
) -> None:
    path = tmp_path / f"malformed.{suffix}"
    path.write_text(content, encoding="utf-8")
    visualizer = Visualizer(output_dir=tmp_path / "artifacts")

    with pytest.raises((ValueError, duckdb.Error)) as error:
        visualizer.register(path, dataset_id="invalid")

    assert str(error.value).strip()
    assert visualizer.datasets() == []


@pytest.mark.parametrize(
    ("suffix", "valid_record", "invalid_record"),
    [
        ("csv", "alpha,2\n", "beta,3,extra\n"),
        ("tsv", "alpha\t2\n", "beta\t3\textra\n"),
        ("jsonl", '{"label":"alpha","value":2}\n', '{"label":\n'),
        ("ndjson", '{"label":"alpha","value":2}\n', "null\n"),
    ],
)
def test_registration_rejects_late_malformed_records_after_preview_and_schema_sample(
    tmp_path: Path, suffix: str, valid_record: str, invalid_record: str
) -> None:
    header = "label,value\n" if suffix == "csv" else "label\tvalue\n" if suffix == "tsv" else ""
    path = tmp_path / f"late.{suffix}"
    path.write_text(header + valid_record * 25_000 + invalid_record, encoding="utf-8")
    visualizer = Visualizer(output_dir=tmp_path / "artifacts")

    with pytest.raises((ValueError, duckdb.Error)):
        visualizer.register(path, dataset_id="invalid")

    assert visualizer.datasets() == []


def _write_xlsx(tmp_path: Path, formula_cache: int | None = None) -> Path:
    openpyxl = pytest.importorskip("openpyxl")
    path = tmp_path / "formulas.xlsx"
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "first data sheet"
    sheet.append([_LABEL, _VALUE])
    sheet.append(["formula", "=1+1"])
    sheet.append(["literal", 5])
    ignored = workbook.create_sheet("other data")
    ignored.append(["different", "schema"])
    ignored.append(["ignored", 9999])
    workbook.save(path)
    workbook.close()
    if formula_cache is not None:
        with ZipFile(path) as source:
            entries = {name: source.read(name) for name in source.namelist()}
        namespace = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        worksheet = ElementTree.fromstring(entries["xl/worksheets/sheet1.xml"])
        cache = worksheet.find(".//s:c[@r='B2']/s:v", namespace)
        assert cache is not None
        cache.text = str(formula_cache)
        entries["xl/worksheets/sheet1.xml"] = ElementTree.tostring(worksheet, encoding="utf-8")
        with ZipFile(path, "w", compression=ZIP_DEFLATED) as output:
            for name, payload in entries.items():
                output.writestr(name, payload)
    return path


@pytest.mark.parametrize("formula_cache", (None, 19), ids=("uncached", "stored-cache"))
def test_optional_xlsx_uses_first_sheet_headers_and_cached_formula_values(
    tmp_path: Path, formula_cache: int | None
) -> None:
    """Exercise the first-sheet/cached-value policy documented by DataSource."""
    path = _write_xlsx(tmp_path, formula_cache)
    original = path.read_bytes()
    visualizer = Visualizer(output_dir=tmp_path / "artifacts")

    profile = visualizer.register(path)

    assert profile.row_count == 2
    assert [column.name for column in profile.columns] == [_LABEL, _VALUE]
    assert profile.preview == [
        {_LABEL: "formula", _VALUE: formula_cache}, {_LABEL: "literal", _VALUE: 5}
    ]
    assert next(column for column in profile.columns if column.name == _VALUE).null_count == (
        1 if formula_cache is None else 0
    )
    result = visualizer.chart(
        profile.dataset_id, {"chart_type": "bar", "x": _LABEL, "aggregation": "count"}
    )
    assert _bar_totals(result) == {"formula": 1, "literal": 1}
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (2, 2, 2)
    assert path.read_bytes() == original
