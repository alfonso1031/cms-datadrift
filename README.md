# CMS DataDrift

An educational, local Python prototype for inspecting quality in the CMS Run2011A dimuon dataset. The project is in its initial stage: it validates an input CSV and exports a JSON report. It does **not yet** create experimental batches, inject changes, perform a statistical test, evaluate classification metrics, or generate charts. These are required next steps; see the [draft technical report](docs/informe_tecnico_borrador.md).

## Data source

- Official CERN Open Data record: https://opendata.cern.ch/record/545
- Direct CSV download: https://opendata.cern.ch/record/545/files/Dimuon_DoubleMu.csv
- CERN identifies this educational dataset as CC0 1.0; it is not suitable for a full physics analysis. CERN and CMS do not endorse work produced using the data.
- Original file and generated data are ignored by Git: download the file to `data/raw/Dimuon_DoubleMu.csv`. The local copy is never modified by the validator. Source details and the downloaded file's hash are in [data provenance](docs/data_provenance.md).

## Run with Docker Compose

Install and start Docker Desktop (or Docker Engine with the Compose plugin). The image pins Python 3.12.10 and its base-image digest. The current prototype has no external Python dependencies; when adding libraries, pin their versions as well.

Download the [official CSV](https://opendata.cern.ch/record/545/files/Dimuon_DoubleMu.csv) to `data/raw/Dimuon_DoubleMu.csv` before running. For example, from the repository root in PowerShell or a Unix shell:

```shell
curl -fL -o data/raw/Dimuon_DoubleMu.csv https://opendata.cern.ch/record/545/files/Dimuon_DoubleMu.csv
```

In Windows PowerShell, if `curl` is an alias for `Invoke-WebRequest`, use `curl.exe` in that command instead. Then run:

```shell
docker compose run --build --rm app
docker compose run --rm --entrypoint python app -m unittest discover -s tests -v
```

The first command writes `results/docker-inspection.json`; the second runs the automated tests. The raw directory is mounted read-only, while the other data directories and `results/` are writable and persist on the host. To inspect another CSV in `data/raw/`, override the default command:

```shell
docker compose run --rm app data/raw/other.csv --output results/other-inspection.json
```

The source code is copied into the image at build time. Rebuild with `--build` after changing it. The first build requires an internet connection to fetch the pinned image. The official CSV is not packaged in the image or repository and must be downloaded separately.

## Run with local Python

Use Python 3.10 or newer. The current prototype uses only the Python standard library. In Windows PowerShell, from the repository root:

```powershell
$env:PYTHONPATH = 'src'
python -m cms_datadrift data/raw/Dimuon_DoubleMu.csv --output results/inspection.json
python -m unittest discover -s tests -v
```

On macOS/Linux use `PYTHONPATH=src python3 -m cms_datadrift data/raw/Dimuon_DoubleMu.csv --output results/inspection.json`, and `PYTHONPATH=src python3 -m unittest discover -s tests -v`. A different CSV can be passed as the first argument. Nonexistent files, missing required columns, malformed rows and empty files cause a controlled error and nonzero exit status. Quality findings are reported as counts; repeated Run + Event keys do not by themselves prove a fault. The current version checks `M`, `pt1` and `pt2` as numeric values; it checks the presence of `Run` and `Event` identifiers, but does not yet validate their numeric types.

## Project layout

- `Dockerfile`, `compose.yaml`: reproducible container and its execution configuration.
- `src/cms_datadrift/`: source code for the command-line validator.
- `tests/`: automated tests for the initial validator.
- `data/raw/`: local original CSV, excluded from Git.
- `data/reference/`, `data/calibration/`, `data/evaluation/`: reserved for disjoint batches.
- `data/altered/`: reserved for labelled modified copies; never overwrite the original.
- `results/`: generated reports and future figures; the initial inspection is tracked, while other generated outputs are ignored by Git for now.
- `docs/`: data provenance, report draft, assignment summary and implementation plan.

Empty directories are retained via `.gitkeep`. Later, the team should explicitly select and commit reproducible numerical results and figures required by the assignment; currently the ignore rules exclude other generated results.

## Scope and next steps

Implement reproducible splitting, batch and scenario generation with retained labels and seeds, calibration using only clean samples, a two-sample KS comparison for `M` and `pt1` or `pt2`, rule and combined decisions, confusion matrices, plots, and the full acceptance tests. Do not interpret synthetic changes as real CMS hardware defects or as a real time series.
