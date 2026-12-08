# Running and Operations

## Requirements

- Windows 10/11
- Python 3.12 and the packages in `requirements.txt`
- **Microsoft Office** (Word, Excel, PowerPoint): required for converting legacy formats and for rendering-based verification
- **NVIDIA GPU** (12GB or more recommended) with `onnxruntime-gpu` and the CUDA/cuDNN runtimes
  - Without a GPU the pipeline runs on the CPU, but very slowly.
  - If the Korean recognition model (`korean_PP-OCRv4_rec_mobile.onnx` and `korean_dict.txt`) is placed in `rapidocr_onnxruntime/models/`, it is used.
- Optional: Bandizip CLI (extracting 7z/rar/egg), Windows HEIF extension (HEIC), `py-spy` (stall diagnosis)

## Preparing the Working Folder

```
<DEID_BASE>/
├─ 1.원본/  2.작업중/  3.완료/      (originals / in progress / completed; created automatically if missing)
└─ 작업기록/                        (work records)
   └─ _대상목록.json               (target list) in config/targets.example.json format
```

Contents of `_대상목록.json` (target list):
- `ext`: the top-level path holding the originals (e.g., an external storage device)
- `projects`: a list of project folder names under that path. Subfolders are written as `parent\child`.

At the start of processing, the originals are copied into `1.원본` (originals); the original location is only read.

**The original mode of operation** was to copy the contents of `src/` into `작업기록/` (work records) and run from there, because some tools look for `_logo_templates` next to the code. Specify the location of the configuration file with `DEID_CONFIG`.

## Running

```powershell
$env:DEID_BASE = 'D:\deid_workspace'
$env:DEID_CONFIG = 'D:\deid_workspace\deid_config.json'
$env:PYTHONIOENCODING = 'utf-8'
cd D:\deid_workspace\작업기록
python orchestrate.py --workers 8
```

- Log: `작업기록/_orchestrator.log`
- Status on one screen: `python _status.py`
- Processing and errors in the last 30 minutes: `python _recent.py 30`
- A single project only: `python drive.py "<project>"`
- Reproducing a single file: `python _debug_fix.py "<project>" "<relative_path>"`

## Administrator Intervention (Control Files)

All are created in `작업기록/<project>/`. They may be created while the pipeline is running.

| File | Effect |
|---|---|
| `_approved` | Approves the review stage immediately (otherwise automatic approval after 60 minutes) |
| `_retry` | Reprocesses only the failed files and re-runs the gate of a "needs attention" (`attention`) project |
| `_redo` | Restarts a finished project from scratch (deletes results and the replacement map) |
| `_map_add.json` | Adds `{original value: pseudonym}`. Workers re-read it for every file, even during processing |
| `_map_remove.json` | Removes `[key…]` from the replacement map. Takes precedence over additions |
| `_shard_n.txt` | Forces the number of shards |
| `작업기록/_stop` | Stops everything gracefully (finishes the current file, then stops). Processing resumes on restart |

Review materials are generated in the preparation stage.
- `_map_review.txt`: a summary of the replacement map by type
- `logo_cands.png`: the list of logo candidates

Logos are added to the bank by selecting their numbers: `python _logo_bank_add.py 0,3,4`.

## Reverting a Wrongly Added Key

Run the following while the worker for that project is stopped.

```powershell
python _reprocess_label.py "<project>" "<key>"           # preview the affected files
python _reprocess_label.py "<project>" "<key>" --apply   # add to the removal list and clear the records of affected files
```

Creating `_retry` afterwards reprocesses only the files whose records were cleared and passes the project through the final gate again.

## Cleanup After Completion

The working folder retains information at the same sensitivity level as the originals. After handing over the results, clean up the following.
- `1.원본/`
- The replacement maps and state in `작업기록/<project>/`
- `_ocr_cache.sqlite`, `_logo_cache.sqlite`
- Rendering and conversion temporary folders

`결과요약.md` (result summary) contains no original identifying values.

## Before Publishing to a Public Repository

```powershell
python scripts\scan_identifiers.py --config D:\deid_workspace\deid_config.json
```

This command checks that the companies, sites, aliases and names in the real configuration, as well as e-mail, IP and phone-number patterns, do not appear in any file of the repository.

Lines that were reviewed and allowed, such as the names of metropolitan administrative regions that are generic place names, are marked `scan:allow` and excluded from the check.
