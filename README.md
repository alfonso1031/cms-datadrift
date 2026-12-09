# CMS DataDrift

Local, reproducible checks for the educational CMS dimuon CSV. The original data are downloaded from CERN and are never modified. The project reports synthetic test changes; it does not diagnose the CMS detector.

## Quick start with Docker

Install and start Docker Desktop. From this repository folder, download the source file and run the experiment:

```powershell
curl.exe -fL -o data/raw/Dimuon_DoubleMu.csv https://opendata.cern.ch/record/545/files/Dimuon_DoubleMu.csv
docker compose run --build --rm app
```

The run writes metrics, per-case decisions, calibration thresholds, split manifests, `reference_statistics.json` and two figures to `results/final/`. Generated CSV batches are saved in the ignored `data/` folders. The raw folder is mounted read-only. The image pins Python 3.12.10 and the Python library versions are pinned in `requirements.txt`.

Run the automated checks:

```powershell
docker compose run --rm --entrypoint python app -m unittest discover -s tests -v
```

To inspect only one file, use `docker compose run --rm app inspect data/raw/Dimuon_DoubleMu.csv`.

## Local Python

With Python 3.12 and the pinned packages installed (`python -m pip install -r requirements.txt`):

```powershell
$env:PYTHONPATH = 'src'
python -m cms_datadrift run --input data/raw/Dimuon_DoubleMu.csv --config config/experiment.json
python -m unittest discover -s tests -v
```

## Project map

- `src/cms_datadrift/`: validation, splitting, synthetic scenarios, detectors, metrics and plots.
- `config/`: fixed experiment seed and parameters.
- `data/raw/`: local CERN source CSV; excluded from Git.
- `data/reference/`, `calibration/`, `evaluation/`, `altered/`: generated local batches; excluded from Git.
- `results/final/`: reproducible results. The report and data source are described in `docs/`.

The source is the [CERN Open Data record 545](https://opendata.cern.ch/record/545). CERN describes it as educational and unsuitable for a full physics analysis. See [data provenance](docs/data_provenance.md), the [technical report](docs/Informe%20CMS%20DataDrift%20PREP%20CERN%202026.md), its [PDF](docs/Informe%20CMS%20DataDrift%20PREP%20CERN%202026.pdf), [editable Word version](docs/Informe%20CMS%20DataDrift%20PREP%20CERN%202026.docx), and [defense deck](docs/Presentacion%20CMS%20DataDrift%20PREP%20CERN%202026.pptx).

The report source is Markdown. Rebuild the Word version with `python -m pip install -r requirements-report.txt` and `python scripts/build_report.py`.
