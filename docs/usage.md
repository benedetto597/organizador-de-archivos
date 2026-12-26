# Usage & Reference Guide

Complete CLI reference, classification rules, safety guarantees, benchmark data, and Python library API for `organizador-de-archivos` (`mediaorg`).

> **Note on CLI flags and output folder names:** CLI flags (`--ejecutar`, `--modo`, `--deshacer`, etc.) and generated directory names (`Fotos`, `Videos`, `Animaciones`, `Documentos`, `BORRAR`, `_ORGANIZADOR`) are in Spanish by design.

---

## CLI options

Entry points:
- `organizar [PATH] [OPTIONS]` (when installed via `pipx` or `pip install`)
- `python organizar.py [PATH] [OPTIONS]` (from a local clone without installing)
- `python -m mediaorg [PATH] [OPTIONS]` (Python module invocation)

| Option | Default | Description |
|---|---|---|
| `ruta` / `--ruta PATH` | `.` | Source folder to organize (positional or explicit flag). |
| `--destino PATH` | Same as `ruta` | Output root folder. Defaults to in-place reorganization (zero extra disk space on the same volume). |
| `--ejecutar` | Off (dry run) | Apply changes to disk. Without this flag the tool only simulates and writes the plan CSV. |
| `--copiar` | Move | Copy files instead of moving them (requires equivalent free disk space). |
| `--forzar` | Off | Skip interactive `ORDENAR` confirmation prompt before applying. |
| `--aplicar-plan CSV` | — | Execute a previously generated plan CSV without re-scanning or re-hashing. Requires `--ejecutar` to write to disk; without `--ejecutar` it simulates from the CSV. |
| `--deshacer JSONL` | — | Revert a previous run using its JSONL manifest. Dry-run by default; combine with `--ejecutar` to apply. |
| `--modo MODE` | `media` | Content scope: `media` (photos, videos, animations — full tree), `archivos` (documents, archives, installers, code, audio, etc. — top level only by default), or `todo` (both — top level only by default). |
| `--profundidad N` | `0` (`media`), `1` (others) | Subdirectory depth to scan (`1` = top-level files only, `0` = unlimited). |
| `--jerarquia SHAPE` | `tipo-fecha-fuente` | Media folder hierarchy: `tipo-fecha-fuente`, `tipo-fecha`, `tipo-fuente`, `fecha`, `tipo`. |
| `--jerarquia-archivos SHAPE` | `categoria-subtipo-anio` | Non-media folder hierarchy: `categoria-subtipo-anio`, `categoria-anio`, `categoria`. |
| `--mes-con-nombre` | Off | Name month folders as `2024-05-Mayo` instead of `2024-05`. |
| `--duplicados MODE` | `pixel` | Duplicate detection depth: `pixel` (byte + decoded pixel BLAKE2b), `byte` (byte BLAKE2b only), or `ninguno` (disabled). |
| `--prefiltro` | Off | Fast JPEG 1/8 DCT scaling prefilter before full pixel decoding. Cuts pixel-phase cost by more than half on large JPEG archives at a negligible theoretical false-negative risk across different encoders. |
| `--incluir-ext EXT...` | — | Extra extensions to treat as media (e.g. `.raf .insv`). |
| `--excluir FOLDER...` | — | Folder names to ignore at any depth during scanning. |
| `--limite N` | `0` (unlimited) | Process at most `N` accepted files (useful for trial runs). |
| `--tamano-minimo BYTES` | `1` | Ignore files smaller than this size in bytes. |
| `--reprocesar` | Off | Include already-organized output folders (`Fotos`, `Documentos`, etc.) to re-sort an existing tree. |
| `--seguir-enlaces` | Off | Follow symlinks and Windows junctions (disabled by default; enables `(st_dev, st_ino)` cycle detection when enabled). |
| `--incluir-ocultos` | Off | Include hidden files, system files, dotfiles, and OS junk (`Thumbs.db`, `desktop.ini`, `.DS_Store`). |
| `--forzar-proyecto` | Off | Allow targeting a folder that is itself a project root (`.git`, `package.json`, `requirements.txt`, etc.). |
| `--procesos N` | `min(16, cores * 2)` | Number of parallel worker processes (minimum 2 by default). |
| `--sin-manifiesto` | Off | Disable writing the JSONL rollback manifest (not recommended). |
| `--log FILE` | `_ORGANIZADOR/log-*.txt` | Custom log file path. |
| `-v`, `--verboso` | Off | Verbose (`DEBUG`) logging. |
| `-q`, `--silencioso` | Off | Errors only (`ERROR`). |
| `--version` | — | Print version and exit. |

### Exit codes

| Code | Meaning |
|---|---|
| `0` | Completed with no failed moves (includes dry runs). |
| `1` | Completed with one or more failed file operations. |
| `2` | Invalid configuration, protected path rejected, or unreadable plan/manifest. |
| `130` | Interrupted by user (`Ctrl+C`); any moves already completed are flushed to the manifest. |

---

## Workflows & examples

### Three-step workflow (simulate, review, apply)

The tool **never moves files by default**. On large external drives, hashing tens of thousands of files can take an hour or more, so the recommended workflow computes the plan once and replays it from CSV:

```bash
# 1. Dry run: scans, hashes, writes _ORGANIZADOR/plan-YYYYMMDD-HHMMSS.csv
organizar "D:\Photos"

# 2. Review the CSV in Excel or any editor (semicolon-delimited, UTF-8 with BOM)

# 3. Apply the reviewed plan without re-hashing
organizar "D:\Photos" --aplicar-plan "D:\Photos\_ORGANIZADOR\plan-20260813-120000.csv" --ejecutar
```

Or compute and apply in a single pass, or copy to another drive:

```bash
organizar "D:\Photos" --ejecutar
organizar "D:\Photos" --destino "E:\Organized" --copiar --ejecutar
```

### Organizing general folders (`archivos` and `todo`)

```bash
organizar "C:\Users\<user>\Downloads" --modo archivos
organizar "D:\Courses" --modo todo
organizar "D:\Work" --modo archivos --profundidad 2
```

Sample output layout in `media` mode:

```text
D:\Photos\
├── Fotos\
│   ├── 2019\2019-06\WhatsApp\IMG-20190606-WA0044.jpg
│   ├── 2023\2023-07\Camara\20230726_124814.jpg
│   ├── 2024\2024-06\Capturas\Screenshot_20240608_193933_WhatsApp.jpg
│   ├── 2024\2024-01\Redes-Sociales\FB_IMG_1704399976041.jpg
│   └── Sin-Fecha\Galeria\...
├── Videos\
│   ├── 2022\2022-10\WhatsApp\VID-20221020-WA0039.mp4
│   └── 2024\2024-09\Camara\20240912_233242.mp4
├── Animaciones\
│   └── 2021\2021-03\Otros\clip.gif
├── BORRAR\
│   ├── copia-exacta\Fotos\...           # identical bytes
│   └── copia-pixel\Fotos\...            # identical pixels, different bytes
└── _ORGANIZADOR\
    ├── plan-20260813-120000.csv         # every planned move (reviewable)
    ├── resumen-20260813-120000.json     # run statistics
    ├── manifiesto-20260813-120000.jsonl # rollback journal
    └── log-20260813-120000.txt
```

Sample output folders in `archivos` mode (17 categories calibrated against a 75,481-file drive census, defined in [mediaorg/categorias.py](../mediaorg/categorias.py)):

```text
Documentos\PDF\2024\                 Instaladores\Ejecutables-Windows\2023\
Documentos\Word\2021\                Instaladores\Imagenes-de-disco\2022\
Documentos\Hojas-de-calculo\         Comprimidos\ZIP\2024\
Documentos\Paginas-guardadas\        Bases-de-datos\Scripts-SQL\2023\
Codigo\Python\2024\                  Redes\Packet-Tracer\2022\
Audio\Comprimido\2019\               Juegos\Switch\2024\
Diseno\3D\2021\                      Certificados-y-llaves\
Maquinas-virtuales\                  Otros-Archivos\<EXT>\
```

Duplicate extensions in the taxonomy raise `ValueError` at import time. Real ambiguities (`.ts` TypeScript vs MPEG, `.key` private key vs Keynote, `.pub`, `.sav`, `.3ds`, `.mm`) are explicitly resolved and documented in [mediaorg/categorias.py](../mediaorg/categorias.py).

### Reverting a run (`--deshacer`)

```bash
# Preview what would be reverted
organizar "D:\Photos" --deshacer "D:\Photos\_ORGANIZADOR\manifiesto-20260813-120000.jsonl"

# Apply rollback
organizar "D:\Photos" --deshacer "D:\Photos\_ORGANIZADOR\manifiesto-20260813-120000.jsonl" --ejecutar
```

Rollback replays recorded operations in reverse order and removes emptied directories. Files that were manually moved afterward are safely skipped instead of aborting the rollback.

### Using `mediaorg` as a Python library

```python
from pathlib import Path
from mediaorg import Configuracion, ModoDuplicados, organizar, texto_resumen

cfg = Configuracion(
    raiz=Path(r"D:\Photos"),
    destino=Path(r"E:\Organized"),
    simulacion=True,
    duplicados=ModoDuplicados.PIXEL,
)
informe = organizar(cfg)
print(texto_resumen(informe))
print(informe.a_dict()["distribucion"]["por_fuente"])
```

---

## Classification & deduplication rules

### Date resolution cascade

Dates are resolved from most to least trustworthy, and the chosen source (`origen_fecha`) is recorded for every file in the plan CSV:

1. **EXIF metadata** (photos): `DateTimeOriginal`, `DateTimeDigitized`, `DateTime`.
2. **Container / document metadata**:
   - Videos (ISO-BMFF): `moov/mvhd.creation_time` and `moov/udta/©day` (parsed in pure Python, including files with `moov` at the end).
   - Documents (stdlib `zipfile` + regex, bounded XML/PDF reads): `dcterms:created` in OOXML (`docProps/core.xml` for `.docx`/`.xlsx`/`.pptx`), `meta:creation-date` / `dc:date` in OpenDocument (`.odt`/`.ods`/`.odp`), and `/CreationDate` in PDF. On a real sample of 283 documents, **179 (63%)** obtained their original creation date here instead of copy-time `mtime`.
3. **Filename patterns**: `IMG-20240512-WA0003`, `20230726_124814`, `Screenshot_20240608_193933`, `VID_20241209_120302`, `FB_IMG_1704399976041`, `2024-05-12 at 14.30.22`, etc.
4. **Filesystem timestamp**: oldest of `mtime` and `st_birthtime` (available on Python 3.12+ / Windows). Copying a file to a backup drive updates its creation time while usually preserving `mtime`, so the earlier timestamp better approximates capture time.

Every candidate date is validated: years before `1990`, future dates, and zeroed clocks are rejected; undated files go to `Sin-Fecha`. Ten-digit numeric gallery IDs (e.g. `1000035167.jpg`) are **not** interpreted as Unix seconds (which would falsely map to 2001); only 13-digit millisecond epochs with a known prefix are accepted.

### Media type & source classification

Media type (`Fotos`, `Videos`, `Animaciones`) is verified via **magic bytes** rather than trusting the extension alone—a `.jpg` that is actually an MP4 container goes to `Videos`, and multi-frame `.webp`/`.png`/`.gif` files go to `Animaciones` (while multi-page TIFF and stereo MPO stay in `Fotos`).

Source rules are deterministic and ordered by priority ([mediaorg/fuentes.py](../mediaorg/fuentes.py)):

| Priority | Folder | Detected by | Example |
|---|---|---|---|
| 1 | `Capturas` | `Screenshot`, `Screen_Recording`, `Captura` | `Screenshot_20240608_193933_WhatsApp.jpg` |
| 2 | `WhatsApp` | `WA` messaging prefix/suffix | `IMG-20190606-WA0044.jpg` |
| 3 | `Redes-Sociales` | `FB_IMG`, `received_`, Instagram, TikTok, Telegram… | `FB_IMG_1704399976041.jpg` |
| 4 | `Editadas` | Editor `-NN` suffix, PicsArt, Remini, PENUP, collage… | `20231008_171110-01.jpeg` |
| 5 | `Camara` | `IMG_`/`VID_`/`DSC`/`PXL` + date, or `yyyymmdd_hhmmss` | `20230726_124814.jpg` |
| 6 | `Galeria` | 9–12 digit numeric IDs | `1000035167.jpg` |
| 7 | `Descargas` | UUIDs, hex hashes, `download`, `unnamed` | `7b0393d7-43ed-….jpg` |
| 8 | `Otros` | Fallback | `family vacation.jpg` |

Rule order resolves key edge cases intentionally: `Screenshot_..._WhatsApp.jpg` is classified as `Capturas` (not `WhatsApp`), and `20231008_171110-01.jpeg` is classified as `Editadas` (not `Camara`). Collision suffixes (`~1`) generated by the tool are deliberately excluded from `Editadas` so `--reprocesar` stays idempotent.

### Four-stage duplicate detection & survivor policy

1. **Size filter:** only files sharing an exact byte size enter byte hashing (in a real 12,000-file sample, only 1,562 files needed byte hashing).
2. **Byte digest:** 128-bit BLAKE2b over 1 MiB chunks (`copia-exacta`).
3. **Image signature filter:** `(width, height, color_mode, frame_count)` collected during the analysis pass. Only one representative per byte-identical component enters this stage, so no image is decoded twice. Optional `--prefiltro` runs a 1/8 JPEG DCT pass within JPEG-only signature groups.
4. **Pixel digest:** 128-bit BLAKE2b over decoded pixel bytes across up to 64 frames (`copia-pixel`), catching copies with altered EXIF or lossless re-encoding.

Stages 2 and 4 merge groups via **union-find** with path compression, ensuring transitivity (if `A == B` by bytes and `B == C` by pixels, `{A, B, C}` forms one group).

**Survivor selection** (deterministic, in order):
1. Trustworthy date (EXIF / container / document / filename) over filesystem `mtime`.
2. Larger file size (usually retains EXIF / higher quality).
3. Older `mtime`.
4. Shorter filename, then lexicographical path order.

---

## Safety model & protections

### What the organizer refuses to touch

| Protection | Behavior |
|---|---|
| **System folders** | Refuses the run if any path component matches Windows system/app names (`Windows`, `Program Files`, `ProgramData`, `AppData` except the OS temp dir, `$RECYCLE.BIN`, `System Volume Information`, `found.00x`, `Recovery`, `System32`, etc.) or the Windows system drive root. On Linux/macOS, also rejects `/` and root-anchored system directories (`/bin`, `/boot`, `/dev`, `/etc`, `/lib`, `/lib32`, `/lib64`, `/libx32`, `/opt`, `/proc`, `/run`, `/sbin`, `/snap`, `/sys`, `/usr`, `/var`, plus `/Applications`, `/Library`, `/System`, `/private/etc`, `/private/var` on macOS, case-insensitive on macOS), with user-data exceptions (`/var/tmp`, `/var/home`, `/var/mnt`, `/var/media`, `/run/media`, `/run/user`, `/usr/home`; on macOS also `/private/var/tmp` and `/System/Volumes/Data/Users`) and an OS temp dir strictly inside a protected zone. Because matching is anchored at `/`, user folders merely named `etc` or `usr` are not affected. |
| **Non-traversable folders** | Never descends into `.git`, `node_modules`, `site-packages`, `.venv`, `__pycache__`, `.gradle`, `.idea`, `.next`, etc., even when scanning a parent folder. |
| **Project roots** | Recognizes ~40 unit markers (`.git`, `package.json`, `requirements.txt`, `pyproject.toml`, `pom.xml`, `__manifest__.py`, `unins000.exe`, `*.sln`, `*.csproj`, etc.). Subfolders with any marker are reported and left untouched. |
| **Strong vs. weak markers** | Rejecting the *start* folder uses only **strong** markers (so a photo folder with a stray `.gitignore` is not falsely blocked), while skipping subfolders uses the full marker set. Unscanned depth-limited folders are inspected one level deeper to catch unzipped modules like `download/real_module/__manifest__.py`. |
| **Destination validation** | `--destino` goes through the same system-folder and project-root checks as the source. |
| **Per-mode output exclusion** | Output folders are excluded from scanning only in the mode that produces them, so `--modo media` will still inspect a pre-existing `Documentos` or `Juegos` folder for photos. |
| **OS junk & hidden files** | Ignores `Thumbs.db`, `desktop.ini`, `.DS_Store`, dotfiles, and Windows hidden/system files by default (`--incluir-ocultos` overrides). |

### Operational & security guarantees

- **Never deletes:** duplicates go to `BORRAR/copia-exacta/` or `BORRAR/copia-pixel/` rather than being deleted; user files are never deleted except when completing a move (removing the source only after hard-linking or after an exclusive-create copy is written and size-verified, or cleaning up a newly created destination if a copy or move fails mid-flight).
- **Non-overwrite behavior (platform note):** resolves name collisions with `~1`, `~2`, … suffixes and checks that the target does not exist before every operation. Developed and measured on Windows (CI runs on Windows and Linux). Moves and `--deshacer` never replace an existing target: on the same volume, Windows uses `os.rename`, while Linux/macOS use hard link + unlink and fall back where hard links are unavailable (such as FAT/exFAT) to `renameat2(RENAME_NOREPLACE)` / `renamex_np(RENAME_EXCL)` or an exclusive-create copy followed by deleting the source (slower); cross-volume moves use that exclusive-create copy on every platform. Copy mode (`--copiar`) never replaces one either: it reserves the target with an exclusive create before copying.
- **Strict path containment:** metadata-derived folder names are sanitized against separators, forbidden characters, and Windows reserved device names; any path containing `..` or Windows hybrid forms (`C:notes.txt`, `\Windows\x`) is rejected outright.
- **Untrusted CSV & manifest validation:** `--aplicar-plan` and `--deshacer` validate every normalized source/destination against the declared root and output tree; manifests require a versioned header.
- **CSV formula neutralization:** filenames starting with `=`, `+`, `-`, `@`, `\t`, or `\r` are prefixed with `'` when written to CSV so Excel cannot execute formulas, and stripped back cleanly when read by `--aplicar-plan`.
- **Crash-isolated parallelism:** worker exceptions degrade to available metadata; if a native image codec crashes a worker process (`BrokenProcessPool`), serial fallback **skips the in-flight batch** rather than re-running the crashing file in the parent process.
- **Windows long paths:** automatically applies the `\\?\` prefix to handle paths beyond 260 characters.

---

## Measured performance & tuning

Measured on the author's personal archive: **57,701 files / 280 GB on a 1 TB USB HDD** (data not published for privacy).

| Operation | Cost per file |
|---|---|
| `stat` (directory entry via `os.scandir`) | 0.03 ms |
| First content access (cold) | 98.6 ms |
| Repeated content access (cached) | 0.10 ms |
| Full JPEG decode | 22.1 ms |
| JPEG `draft` 1/8 decode (`--prefiltro`) | 10.1 ms |

Because first-open disk seek latency dominates over CPU, scanning never opens files and the parallel analysis phase reads magic bytes, image dimensions/mode/frames, and EXIF date from a **single file open**.

- **Single-open impact (5,000 cached files):** `550 s` → `11.9 s`.
- **Worker oversubscription on cold USB HDD files (8 cores):**

| Workers (`--procesos`) | Cold cost / file | Projected for 57,701 files |
|---|---|---|
| 7 (`cores - 1`) | 62.8 ms | ~60 min |
| 16 (default: `min(16, cores * 2)`) | **31.2 ms** | **~30 min** |

Oversubscribing cores lets the disk service queued I/O requests concurrently while the cap of `16` bounds peak RAM from decoded images. On SSDs, lowering `--procesos` to the physical core count is usually sufficient.

---

## Module reference

| Module | Responsibility |
|---|---|
| `mediaorg/config.py` | Immutable validated `Configuracion`, protected path rules, and enums. |
| `mediaorg/errores.py` | Custom exception hierarchy (`ErrorOrganizador` and subclasses). |
| `mediaorg/registro.py` | Logging setup, byte/duration formatting, and console progress bar. |
| `mediaorg/rutas_seguras.py` | Filename sanitization, Windows `\\?\` long paths, `~N` collisions, strict containment. |
| `mediaorg/tipos.py` | Media classification by extension and 32-byte magic headers. |
| `mediaorg/categorias.py` | 17-category non-media taxonomy with import-time duplicate checks. |
| `mediaorg/documentos.py` | Stdlib creation-date extraction for OOXML, OpenDocument, and PDF. |
| `mediaorg/fechas.py` | 4-tier date cascade (EXIF → ISO-BMFF/document → filename → filesystem). |
| `mediaorg/fuentes.py` | Priority-ordered deterministic source rules. |
| `mediaorg/escaneo.py` | `os.scandir` tree walker with depth limits, junk filters, and project-root detection. |
| `mediaorg/huellas.py` | BLAKE2b byte/pixel/JPEG-DCT worker functions and `FirmaImagen`. |
| `mediaorg/paralelo.py` | Process pool with crash-safe serial fallback. |
| `mediaorg/metadatos.py` | Single-open parallel analysis returning serializable `Analisis` records. |
| `mediaorg/duplicados.py` | Two-level byte + pixel duplicate detection with union-find. |
| `mediaorg/planificador.py` | Pure policy layer: target paths, survivor selection, `Plan` construction. |
| `mediaorg/ejecutor.py` | Safe move/copy execution, immediate-flush JSONL manifest, and `--deshacer` rollback. |
| `mediaorg/reportes.py` | Formula-safe CSV export/import, JSON summary, and console report. |
| `mediaorg/aplicacion.py` | Top-level pipeline orchestration (`organizar`, `aplicar_plan_existente`). |
| `mediaorg/cli.py` | `argparse` CLI, interactive confirmation, and exit code contract. |
