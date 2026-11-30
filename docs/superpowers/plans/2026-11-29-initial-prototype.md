# CMS DataDrift Initial Prototype Implementation Plan

**Goal:** Provide a reproducible starter project for validating the official CMS CSV and collecting evidence for the full assignment.

**Architecture:** A standard-library Python package reads CSV files, reports schema and per-column quality checks, and writes a JSON report. The remaining experiment stages are explicitly tracked in the technical report.

**Tech Stack:** Python 3.10+, csv, json, hashlib, unittest.

**Spec:** `docs/assignment-summary.md` (derived from the assignment supplied by the team).

## Tasks

- [x] Download the official input locally; document URL, hash, size, and row count.
- [x] Write and run failing tests for valid records, malformed inputs, and quality checks.
- [x] Implement a command-line validator and JSON reporting without altering the input.
- [x] Run tests and validate the downloaded data; document measured values and pending experiment evidence.
- [ ] Publish source, report, folder structure and initial inspection; keep the original CSV local.
