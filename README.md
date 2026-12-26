# File Organizer

[![Tests](https://github.com/benedetto597/organizador-de-archivos/actions/workflows/tests.yml/badge.svg)](https://github.com/benedetto597/organizador-de-archivos/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Pillow](https://img.shields.io/badge/Pillow-10--13-3776AB)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A Python CLI and library (`mediaorg`) that sorts media and general files into deterministic **category / date / source** folders and isolates exact byte- and pixel-level duplicates into a `BORRAR` quarantine folder **without ever deleting a file**. Dry-run by default: every run emits a reviewable CSV plan that can be applied later without re-hashing, backed by a JSONL rollback manifest and project/system-folder protections.

## Overview

Sorting tens of thousands of mixed photos, videos, and downloads across external drives usually breaks in two ways: naive recursive scripts dismantle git repositories, `node_modules`, virtual environments, or installed apps, and byte-only deduplication misses images re-saved with altered EXIF metadata.

`organizador-de-archivos` solves this with two operating modes and strict safety boundaries:

- **`media`** (default) — recursively sorts photos, videos, and animations into `type / YYYY / YYYY-MM / source`, verifying file types by magic bytes and detecting duplicates down to decoded pixels.
- **`archivos`** (and **`todo`**) — sorts documents, archives, installers, code, audio, and 11 other categories into `category / subtype / year`, restricted to the top level (`--profundidad 1`) by default so nested project folders stay intact.

## Features

- **Dry-run first with replayable plans:** never touches disk unless `--ejecutar` is passed; writes `_ORGANIZADOR/plan-*.csv` on every run so you can review and replay it via `--aplicar-plan` without repeating expensive hashing.
- **Two-stage deduplication with union-find:** filters by file size before 128-bit BLAKE2b byte hashing, then filters by `(width, height, mode, frames)` image signatures (plus optional JPEG 1/8 DCT `--prefiltro`) before 128-bit BLAKE2b pixel hashing; merges groups transitively and quarantines copies in `BORRAR/copia-exacta/` or `BORRAR/copia-pixel/`.
- **4-tier date cascade:** EXIF tags → ISO-BMFF video boxes (`moov/mvhd`, `udta/©day`) and OOXML/OpenDocument/PDF metadata (pure stdlib) → filename patterns → earliest of `mtime`/`st_birthtime`, rejecting invalid dates (`< 1990`, future, or 10-digit gallery IDs).
- **Magic-byte type verification & deterministic source rules:** reclassifies misnamed files (e.g., MP4 inside `.jpg`) and separates `Capturas`, `WhatsApp`, `Redes-Sociales`, `Editadas`, `Camara`, `Galeria`, `Descargas`, and `Otros` by priority.
- **Project-root & system-folder protection:** refuses to run on OS/app directories (`Windows`, `Program Files`, `AppData`, `$RECYCLE.BIN`, system drive root, and Linux/macOS system directories such as `/etc`, `/usr`, `/var`, `/System`) and stops at ~40 project/unit markers (`.git`, `package.json`, `requirements.txt`, `pom.xml`, `__manifest__.py`, `unins000.exe`, etc.).
- **Reversible & hardened:** flushes every move immediately to a JSONL manifest (`--deshacer`), resolves name collisions with `~1` suffixes, neutralizes CSV spreadsheet formulas, rejects `..` / Windows hybrid paths, and uses `\\?\` for Windows long paths.

## Architecture

Policy (computing the `Plan`) is separated from side effects (moving files), so dry runs inspect the exact `Plan` object that `--ejecutar` applies.

```mermaid
flowchart LR
    SCAN["Scan<br/>(os.scandir, no file opens;<br/>skips system and project roots)"]
    CLASS["Classify (parallel, 1 open)<br/>magic bytes, category/source,<br/>4-tier date, image signature"]
    DUP["Duplicate detection<br/>size filter -> BLAKE2b byte hash<br/>-> signature + optional DCT -> pixel hash<br/>(union-find)"]
    PLAN["Plan (pure policy)<br/>survivor choice, target paths,<br/>collision ~N, CSV plan"]
    GATE{"--ejecutar?"}
    DRY["Dry run<br/>(no disk moves;<br/>CSV + JSON summary)"]
    APPLY["Apply (move or copy)"]
    TREE["Organized folders<br/>(Fotos, Videos, Documentos...)"]
    QUAR["BORRAR quarantine<br/>(copia-exacta / copia-pixel;<br/>never delete)"]
    MANIF["JSONL manifest<br/>(--deshacer rollback)"]

    SCAN --> CLASS --> DUP --> PLAN --> GATE
    GATE -->|No| DRY
    GATE -->|Yes| APPLY
    APPLY --> TREE
    APPLY --> QUAR
    APPLY --> MANIF
```

| Stage | Module(s) | What happens |
|---|---|---|
| **Scan** | `escaneo.py`, `config.py` | Walks the tree with `os.scandir` without opening files; enforces depth limits, OS junk filters, and project-root boundaries. |
| **Classify** | `metadatos.py`, `tipos.py`, `categorias.py`, `fechas.py`, `documentos.py`, `fuentes.py` | Opens each file once in a worker pool to read magic bytes, EXIF/container/document dates, source rules, and image signatures. |
| **Deduplicate** | `duplicados.py`, `huellas.py`, `paralelo.py` | Runs size-filtered BLAKE2b byte hashing and signature-filtered BLAKE2b pixel hashing; merges transitive components via union-find. |
| **Plan & Report** | `planificador.py`, `reportes.py` | Picks deterministic survivors, resolves `~N` collisions, validates path containment, and writes formula-safe CSV + JSON summaries. |
| **Apply & Undo** | `ejecutor.py`, `rutas_seguras.py` | Moves or copies files into organized folders or `BORRAR` quarantine, flushing each operation to JSONL for `--deshacer`. |

## Safety and performance

- **Zero deletions and non-overwrite checks:** duplicates are quarantined under `BORRAR`, name collisions get `~N` suffixes, targets are verified free before every move, and failed mid-flight copies clean up partial destination files.
- **Platforms:** developed and measured on Windows; CI runs on both Windows and Linux. Moves and `--deshacer` never replace an existing target: on the same volume, Windows uses `os.rename`, while Linux/macOS use hard link + unlink and fall back where hard links are unavailable (such as FAT/exFAT) to `renameat2(RENAME_NOREPLACE)` / `renamex_np(RENAME_EXCL)` or an exclusive-create copy followed by deleting the source (slower); cross-volume moves use that exclusive-create copy on every platform. Copy mode (`--copiar`) never replaces one either: it reserves the target with an exclusive create before copying. System-folder protection checks Windows directory names as before, and on Linux/macOS also rejects `/` and root-anchored system directories (`/bin`, `/boot`, `/dev`, `/etc`, `/lib`, `/lib32`, `/lib64`, `/libx32`, `/opt`, `/proc`, `/run`, `/sbin`, `/snap`, `/sys`, `/usr`, `/var`, plus `/Applications`, `/Library`, `/System`, `/private/etc`, `/private/var` on macOS) with user-data exceptions such as `/var/home`, `/var/tmp`, `/run/media`, `/run/user`, and `/System/Volumes/Data/Users`; because matching is anchored at `/`, a user folder merely named `etc` or `usr` is not affected.
- **Measured on a real archive** (57,701 files / 280 GB on a 1 TB USB HDD; data private): single-open parallel analysis cut 5,000 cached files from **550 s → 11.9 s**, and oversubscribing workers (`min(16, cores * 2)` vs 7 on 8 cores) cut cold-file cost from **62.8 ms → 31.2 ms** per file.

See [docs/usage.md](docs/usage.md) for the full CLI option table, classification rules, security guarantees, benchmarks, and Python library API.

## Tech stack

| Layer | Technology |
|---|---|
| Language | Python 3.10+ (CI runs 3.10, 3.13, and 3.14 on Windows and Linux; Python 3.12+ on Windows adds `st_birthtime` fallback) |
| Image decoding & EXIF | Pillow 10–13 (`Pillow>=10.0,<14`, `MIT-CMU` — only dependency) |
| Hashing, video/doc parsing & CLI | Python standard library (`hashlib` BLAKE2b, `zipfile`, `struct`, `argparse`, `csv`, `json`) |
| Concurrency | `multiprocessing` process pool with crash-isolated serial fallback |
| Packaging & CI | `setuptools` (`pyproject.toml`, `organizar` console script) + GitHub Actions |
| Testing | `unittest` + `doctest` (zero extra test dependencies) |

## Getting started

### Prerequisites

- Python 3.10 or higher (`pip` or `pipx` available).

### Install

**Recommended (`pipx`):** installs the `organizar` command in an isolated environment.

```bash
pipx install git+https://github.com/benedetto597/organizador-de-archivos.git
```

**In a virtual environment (`pip`):** install directly from Git or from a local clone.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install git+https://github.com/benedetto597/organizador-de-archivos.git

# Or from a local clone:
git clone https://github.com/benedetto597/organizador-de-archivos.git
cd organizador-de-archivos
python -m pip install .
```

**Without installing the package:** install dependencies from `requirements.txt` and invoke `python organizar.py` directly.

```bash
git clone https://github.com/benedetto597/organizador-de-archivos.git
cd organizador-de-archivos
python -m pip install -r requirements.txt
```

### Run (simulate → review → apply)

> Note: CLI flags and output folder names are in Spanish (`--ejecutar`, `--modo`, `--aplicar-plan`, `--deshacer`). Without installing, replace `organizar` with `python organizar.py` or `python -m mediaorg`. Full reference in [docs/usage.md](docs/usage.md).

```bash
# 1. Dry run (writes _ORGANIZADOR/plan-*.csv, moves nothing)
organizar "D:\Photos"

# 2. Apply the reviewed CSV plan without re-hashing
organizar "D:\Photos" --aplicar-plan "D:\Photos\_ORGANIZADOR\plan-20260813-120000.csv" --ejecutar

# Organize general files (top-level only by default) or revert a run
organizar "C:\Users\<user>\Downloads" --modo archivos
organizar "D:\Photos" --deshacer "D:\Photos\_ORGANIZADOR\manifiesto-20260813-120000.jsonl" --ejecutar
```

### Sample dry-run output

Real run of `python organizar.py <tmp>\mediaorg-demo --modo todo --procesos 2` on a temporary folder containing a camera photo + exact copy, a WhatsApp PNG + re-saved pixel-identical PNG, a WhatsApp screenshot, a PDF with embedded creation date, and a `my-app/` project subfolder (temp prefix abbreviated):

```text
========================================================================
 RESUMEN  -  SIMULACION (no se movio nada)
========================================================================
  Origen              : <tmp>\mediaorg-demo
  Destino             : <tmp>\mediaorg-demo
  Modo                : todo   (profundidad: 1)
  Jerarquia media     : tipo-fecha-fuente
  Jerarquia archivos  : categoria-subtipo-anio
  Duplicados          : pixel
  Duracion            : 6s

  Archivos vistos     : 6
  Aceptados           : 6  (2.1 KB)  [media: 5 | otros: 1]
  Ignorados por tipo  : 0
  Carpetas intactas   : 1 proyectos + 0 de sistema + 1 por profundidad
  Ya ordenados        : 0
  Movimientos         : 6  (2.1 KB)

  Grupos duplicados   : 2
  Copias a BORRAR     : 2  (870 B recuperables)
  Hash de bytes       : 2 de 2 candidatos
  Hash de pixeles     : 2 de 2 candidatos

  Por tipo
    foto                          5  #######################
    desconocido                   1  #####
  Por categoria
    Documentos                    1  ############################
  Por subtipo
    PDF                           1  ############################
  Por fuente
    WhatsApp                      2  ###########
    Camara                        1  ######
    Editadas                      1  ######
    Capturas                      1  ######
  Por anio
    2024                          4  ############################
  Origen de la fecha
    nombre                        5  #######################
    documento                     1  #####

  Carpetas que se dejaron intactas (1):
    - <tmp>\mediaorg-demo\my-app  [package.json]

  Detalle CSV         : <tmp>\mediaorg-demo\_ORGANIZADOR\plan-20261207-120003.csv

  Nada se movio. Revisa el CSV y vuelve a ejecutar con --ejecutar
  para aplicar exactamente este plan.
========================================================================
```

## Testing

```bash
python -m unittest discover -s tests -t . -v
```

Runs **250 tests** (`unittest` + docstring doctests, zero external test dependencies) covering filename patterns, ISO-BMFF parsing with trailing `moov`, path traversal and Windows hybrid-path sanitization, transitive union-find deduplication, non-overwrite checks, worker pool recovery, and end-to-end organize + rollback runs. [tests/test_seguridad.py](tests/test_seguridad.py) adds regression tests for CSV formula injection, untrusted manifests, and malformed files.

## Project structure

```text
pyproject.toml             Package metadata, dependencies, and `organizar` entry point
organizar.py               Uninstalled CLI entry point (safe Windows multiprocessing guard)
requirements.txt           Pillow >=10.0.0,<14 (only dependency)
mediaorg/
  cli.py                   CLI arguments, interactive confirmation, exit codes
  aplicacion.py            End-to-end pipeline orchestration
  config.py                Immutable validated config and protected path lists
  escaneo.py               os.scandir walker with depth and project-root guards
  metadatos.py             Single-open parallel file analysis
  tipos.py                 Extension + 32-byte magic-header media detection
  categorias.py            17 non-media categories and subtype taxonomy
  fechas.py                EXIF, ISO-BMFF, filename, and filesystem date cascade
  documentos.py            Stdlib OOXML, OpenDocument, and PDF date extractor
  fuentes.py               Priority-ordered source classification rules
  huellas.py               BLAKE2b byte, pixel, and JPEG DCT hashing workers
  duplicados.py            Two-stage deduplication with union-find
  planificador.py          Pure destination and survivor policy
  ejecutor.py              Safe move/copy executor, JSONL manifest, and rollback
  reportes.py              Formula-safe CSV plan, JSON summary, console report
  rutas_seguras.py         Sanitization, \\?\ long paths, collisions, containment
  paralelo.py              Process pool with crash-safe serial fallback
tests/                     250 unittest + doctest + security regression tests
docs/usage.md              Full CLI options, rules, safety model, and benchmarks
.github/
  workflows/tests.yml      CI matrix (Windows & Linux, Python 3.10 / 3.13 / 3.14 + Pillow 10.0)
  scripts/humo.py          End-to-end smoke test for the installed `organizar` command
```

## License

[MIT](LICENSE) © 2026 Edgar Benedetto
