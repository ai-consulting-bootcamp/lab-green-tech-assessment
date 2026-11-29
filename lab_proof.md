# Lab proof | Defend your stack’s carbon story

**Path A · Forward-looking assessment · Nilaris pump schema discovery**

Start with the [12-slide presentation](Nilaris_Green_Software_Carbon_Story.pdf) (title + 11 content slides). The audience is the CTO of a DACH industrial trading company. Its technical office needs to turn historical pump RFQs in Google Drive into reusable, expert-approved Product Type Schemas. The proposed flow uses Python for Drive intake, LangGraph for processing with a hosted OpenAI API, an expert review interface, PostgreSQL for versioned records, and on-demand Excel export.

**One unit of value (R)** is one expert-approved version of a centrifugal-pump Product Type Schema, committed to the database and available to export as Excel. Repeat exports do not increment R.

## Reproduce the local run

The [runner](run_lab.py) needs Python 3.10+ and the dependency in [requirements.txt](requirements.txt). Run from the repository root. The output directory must be new.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run_lab.py inputs/manifest.json inputs/expert_review.json reproduced_run
```

The demonstrated run used the same command with output directory `evidence`. The [input manifest](inputs/manifest.json) represents Drive metadata and acquired files. It lists the same synthetic [pump RFQ](inputs/pump_rfq.txt) revision twice and a scan-only PDF metadata entry. The [authored review decision](inputs/expert_review.json) records the reviewer's rename, quote requirements and explicit approval under a demo reviewer ID. No live reviewer interface is involved in this replay.

## Observed result

| Step | Evidence |
| --- | --- |
| Intake and processing | Three intake entries. One text revision processed, one duplicate skipped after a byte-hash check, and one scan-only PDF metadata entry skipped before opening the file. The skipped PDF has no payload in the fixture. |
| Proposal | Three fields with source line references. Flow rate, differential head, and wetted material. |
| Review and edit | The replay applies the explicit rename to **Volumetric flow rate** and sets it and **Differential head** as required for a quote. |
| Approval and storage | One approved schema, version 1, committed atomically and read back from [SQLite](evidence/approved_schema.sqlite3). |
| Final output | [Excel workbook](evidence/Nilaris_Approved_Pump_Schema.xlsx) exported from database readback. The runner reopened it and verified the header and all three rows against that record. |

The complete [run evidence](evidence/run_evidence.json) includes intake status, source hashes and line references, the original candidates, the explicit review decision, the database record, and the Excel reload result.

**Limitation observed.** The scan-only PDF entry was skipped. The run covers the local intake boundary onward using synthetic data, deterministic extraction, a recorded review decision, and SQLite. Live Drive access, model inference, reviewer interaction, PostgreSQL, energy and emissions are outside this run. It shows one duplicate processing operation avoided and zero model calls. It cannot quantify model calls avoided, kWh, or carbon savings for the proposed stack.

## Path A lever table

| Lever | Current assumption to verify | Alternative to test |
| --- | --- | --- |
| Model / size | A hosted general-purpose OpenAI model handles most text. Candidate quality on difficult RFQs is unknown. | Parse explicit fields locally and test smaller-model routing against an expert-labeled set, with fallback for ambiguity. |
| Call pattern | Repeat intake or retries can send an unchanged revision for extraction again. Frequency is unknown. | Reuse validated results per tenant, source revision, hash, and parser, prompt and model versions. |
| Infrastructure / region / retention | A small persistent database and intermittent workers are plausible. The model region and retained volume are unknown. | Right-size workers, expire disposable intermediates under policy, and test lower-intensity scheduling for flexible backfills when the execution region is known. |

Methodology reference: [Green Software Foundation Software Carbon Intensity specification](https://sci.greensoftware.foundation/).
