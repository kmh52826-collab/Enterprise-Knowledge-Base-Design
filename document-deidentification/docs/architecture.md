# Architecture

## Working Folder

All work takes place in a single folder designated by the environment variable `DEID_BASE`.

```
<DEID_BASE>/
├─ 1.원본/        (originals) copies of the source files (copied from the source repository with robocopy; the true originals are only read)
├─ 2.작업중/      (in progress) results of projects being processed
├─ 3.완료/        (completed) results of projects that passed the final gate (moved automatically)
└─ 작업기록/      (work records)
   ├─ _대상목록.json         (target list) projects to process (format: config/targets.example.json)
   ├─ _orchestrator.json     stage of each project
   ├─ _orchestrator.log      progress log
   ├─ _진행현황.md           (progress status) one line each time a project finishes
   ├─ _logo_templates/       logo bank (bank.json + template PNGs)
   ├─ _ocr_cache.sqlite      on-disk OCR result cache (contains document text, so it is deleted when the work is done)
   └─ <project>/
      ├─ _state.json         file list, replacement map, per-file processing/verification records (basis for resuming)
      ├─ _repl_map.json      replacement map (original value → pseudonym)
      ├─ _select.json        files excluded during selection, with reasons
      ├─ _map_add.json       replacements added by the administrator (re-read for every file, even during processing)
      ├─ _map_remove.json    keys to remove (e.g., common words misidentified as identifiers)
      ├─ _review_ready / _approved / _retry / _redo   control files (operations.md)
      └─ 결과요약.md          (result summary) the only file kept when finished; working files are cleaned up
```

In early operation, the code files were kept in `작업기록\` as well. Consequently, some tools look for a folder and a file located next to the code (`_logo_templates`, `en_words.txt`). Copying the contents of this repository's `src\` into `작업기록\` and running from there reproduces the original setup.

## Project Stages

`orchestrate.py` manages the following stages for each project. The state is stored in `_orchestrator.json`.

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> copying: picked up by a preparation thread
    copying --> review: copy, inventory, selection, replacement map, review materials
    copying --> copy_failed: failed to read originals
    review --> approved: _approved or 60 minutes elapsed
    approved --> processing: picked up by a worker (drive.py)
    processing --> final_gate: processing done, no missing records
    processing --> attention: abnormal exit or missing records
    final_gate --> finished: pass → result summary → cleanup → move to 3.완료
    final_gate --> attention: failures remain
    attention --> approved: _retry (after code fixes)
    finished --> queued: _redo (restart from scratch)
```

- **Two preparation threads** handle everything from copying the originals to generating the review materials. They prepare a set number of projects (`PREP_AHEAD`) ahead of the processing workers.
- **N processing workers** (`--workers`) each take one approved project at a time and run `drive.py` as a new process.
- **The final gate** always runs as a new process (`final_gate.py`), so that rules revised during the work take effect immediately.
- The pipeline can be stopped at any point and resumes on restart. A project that was being processed reverts to `approved`, and only the remaining files are processed, based on the per-file records (`_state.json`).

## Processing a Single Project (drive.py)

```
inventory  file list (extension, size, type)
map        automatic replacement-map construction (detect.MapBuilder), only if none exists
normalize  map variant spellings of the same company or site to one pseudonym (fix_map_consistency)
audit      _map_audit --fix : remove keys at risk of over-replacement
augment    _roman_names : find romanized spellings of Korean name keys in the originals and assign the same pseudonym
shard      if many files remain, split them across n processes → merge state and replacement maps
process    per file: process → verify → fix and reprocess (perfile.verify_and_fix)
           every 5 files, re-verify the previous 5 with the current map; every 10 files, generate a first-page comparison image of original and result (checkpoint)
retry      one more attempt for files that failed verification
final gate re-verify and reprocess results whose version has changed
exhaustive verify_existing → if anything remains, augment_and_reprocess (up to 2 rounds)
post-check missing-file reconciliation, image comparison, open check, OCR re-check of result images
```

## Processing a Single File (run_project.phase_process)

| Source format | Processing |
|---|---|
| docx/xlsx/pptx family | Direct replacement in the XML inside the ZIP (including Office and Visio documents embedded in the document); OCR masking and logo masking of embedded images; cleanup of metadata, hidden names and paths; macro removal |
| doc/xls/ppt/rtf | Conversion to the modern format via Office COM → processed as above (the result carries the modern extension) |
| PDF | Text-layer redaction + OCR masking of page images; removal of digital-signature fields; large PDFs processed as parallel chunks (bigpdf) |
| Images | Masking of OCR text boxes + masking of logo matches; HEIC files after conversion to JPEG |
| zip (and tar/7z/rar/egg) | Each contained file processed under the same rules and re-archived (non-zip archives are extracted and repacked as zip) |
| txt/csv/log/html/xml | Replacement after encoding detection (CP949/UTF-8; for mixed encodings the original bytes are preserved) |
| File and folder names | The same replacement map is applied |
| Video, CAD, password-protected documents, corrupted files | Unprocessed (reason recorded) |

## Module Map

| Role | Modules |
|---|---|
| Orchestration | `orchestrate.py` (overall), `drive.py` (project), `run_project.py` (stage implementation and state), `select_files.py` (selection) |
| Detection and replacement map | `detect.py` (rules and labels), `mapfix.py` (augmentation rules), `deid_config.py` (project-specific lists) |
| Replacement | `engine.py` (replacement engine), `processors.py` (per format), `convert_office.py` (Office COM), `bigpdf.py` |
| Images | `ocr_mask.py` (OCR masking), `ocr_server.py` (GPU OCR server), `logo_mask.py` (logo matching), `vecmask.py` (vector-shape logos), `_disk_cache.py` |
| Verification | `verify_file.py` (per-file verification), `perfile.py` (fix loop), `final_gate.py` (final gate), `verify_existing.py`/`augment_and_reprocess.py` (exhaustive check and augmentation) |
| Post-checks | `account_missing.py`, `compare_images.py`, `_open_check.py`, `ocr_verify.py`, `state_summary.py`, `make_summary.py` |
| Operational tools | `_status.py`, `_recent.py`, `_show_map.py`, `_map_audit.py`, `_map_add_tool.py`, `_reprocess_label.py`, `_roman_names.py`, `_logo_candidates.py`, `_logo_bank_add.py`, `_debug_fix.py` |
