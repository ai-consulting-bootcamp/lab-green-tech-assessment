"""Replay a synthetic intake and an explicit expert decision in a fresh output directory."""
import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

FIELDS = {
    "Flow rate": ("volumetric_flow_rate", "decimal", "m³/h"),
    "Differential head": ("differential_head", "decimal", "m"),
    "Wetted material": ("wetted_material", "text", None),
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def process_manifest(manifest_path):
    candidates, events, seen = [], [], {}
    manifest = read_json(manifest_path)
    for entry in manifest["documents"]:
        identity = (entry["id"], entry["revision"])
        path = manifest_path.parent / entry["path"]
        event = {"source_id": identity[0], "revision": identity[1], "file": path.name}
        events.append(event)
        if path.suffix.lower() != ".txt":
            event["status"] = "skipped_unsupported_format"
            continue
        content = path.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        event.update(bytes_read=len(content), sha256=digest)
        if identity in seen:
            if digest != seen[identity]:
                raise ValueError(f"Conflicting bytes for source revision {identity}")
            event["status"] = "duplicate_processing_skipped"
            continue
        seen[identity] = digest
        event["status"] = "processed"
        for number, line in enumerate(content.decode("utf-8").splitlines(), start=1):
            label, sep, example = line.partition(": ")
            if sep and label in FIELDS:
                field_id, field_type, unit = FIELDS[label]
                candidates.append({
                    "field_id": field_id,
                    "name": label,
                    "type": field_type,
                    "unit": unit,
                    "example": example,
                    "evidence": {**event, "line": number, "text": line},
                })
    return manifest["product_type"], candidates, events


def approve(candidates, review):
    if review["decision"] != "approve" or not review["reviewer"]:
        raise ValueError("An explicit approval and reviewer are required")
    names = [field["name"] for field in candidates]
    if not names or names != review["expected_candidate_names"]:
        raise ValueError("The proposed candidates differ from the reviewed list")
    if set(review["renames"]) - set(names):
        raise ValueError("The review renames an unknown candidate")
    edited = [review["renames"].get(name, name) for name in names]
    required = set(review["required_for_quote"])
    if len(set(edited)) != len(edited) or not required.issubset(edited):
        raise ValueError("Invalid reviewed attribute names")
    return [
        {**candidate, "name": name, "required_for_quote": name in required}
        for candidate, name in zip(candidates, edited)
    ]


def persist_and_read(path, product_type, reviewer, attributes):
    with closing(sqlite3.connect(path)) as db:
        with db:
            db.execute("""CREATE TABLE approved_schema (
                product_type TEXT, version INTEGER, reviewer TEXT, attributes TEXT NOT NULL,
                PRIMARY KEY (product_type, version)
            )""")
            db.execute("INSERT INTO approved_schema VALUES (?, ?, ?, ?)",
                       (product_type, 1, reviewer, json.dumps(attributes)))
    with closing(sqlite3.connect(path)) as db:
        row = db.execute("SELECT * FROM approved_schema").fetchone()
    return dict(product_type=row[0], version=row[1], reviewer=row[2], attributes=json.loads(row[3]))


def export_and_verify(path, record):
    book = Workbook()
    sheet = book.active
    sheet.title = "Approved Schema"
    headers = ("Product type", "Version", "Attribute ID", "Attribute", "Type", "Unit",
               "Required for quote", "Example", "Source evidence")
    rows = [headers]
    for field in record["attributes"]:
        source = field["evidence"]
        rows.append((record["product_type"], record["version"], field["field_id"], field["name"],
                     field["type"], field["unit"], field["required_for_quote"], field["example"],
                     f'{source["source_id"]}@{source["revision"]} line {source["line"]}'))
    for row in rows:
        sheet.append(row)
    for cell in sheet[1]:
        cell.font = Font(color="FFFFFF", bold=True)
        cell.fill = PatternFill("solid", fgColor="183A34")
    for column, width in zip("ABCDEFGHI", (23, 11, 24, 27, 12, 12, 23, 24, 25)):
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    book.save(path)
    reopened = load_workbook(path, read_only=True)
    try:
        if list(reopened["Approved Schema"].values) != rows:
            raise ValueError("Excel readback differs from the approved database record")
    finally:
        reopened.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("review", type=Path)
    parser.add_argument("output", type=Path, help="a new output directory")
    args = parser.parse_args()
    product_type, candidates, events = process_manifest(args.manifest)
    review = read_json(args.review)
    approved = approve(candidates, review)
    args.output.mkdir()
    record = persist_and_read(args.output / "approved_schema.sqlite3", product_type,
                              review["reviewer"], approved)
    if (record["product_type"], record["version"], record["reviewer"], record["attributes"]) != (
        product_type, 1, review["reviewer"], approved
    ):
        raise ValueError("Database readback differs from the approved schema")
    export_and_verify(args.output / "Nilaris_Approved_Pump_Schema.xlsx", record)
    proof = {
        "scope": "local replay of synthetic Drive metadata and downloaded file",
        "intake_events": events,
        "proposed_attributes": candidates,
        "review": review,
        "sqlite_readback": record,
        "xlsx_readback_verified": True,
        "model_calls": 0,
        "energy_or_carbon_measured": False,
    }
    report = json.dumps(proof, ensure_ascii=False, indent=2)
    (args.output / "run_evidence.json").write_text(report + "\n", encoding="utf-8")
    print("Approved v1. Verified SQLite and Excel readback.")


if __name__ == "__main__":
    main()
