# De-identification Pipeline for Project Deliverables

A **local automated pipeline** that located identifying information in 120,000 project deliverables (Office, PDF, image and archive files; 466GB) and either replaced it with pseudonyms or masked it.

- **Purpose:** these deliverables are to be used in an ongoing project. They contain each company's confidential information, so they were de-identified.
- **Replaced:** client company names, sites, names of persons in charge, server names, IP addresses, email addresses, telephone numbers, postal addresses, accounts, passwords, logos
- **Retained:** test values, configuration values, dates, document numbers, public product names (SAP, Oracle, etc.)
- **Acceptance criterion:** the original format and styling are preserved. Verification covers not only the text but also the page as it appears when a person opens the document; only files that pass are kept.

> This repository contains no original documents, no output files and no real client information.
> Project-specific values such as the lists of client companies and sites are kept in configuration files outside the code; the repository contains only fictitious example values.

---

## At a Glance

- **Scope:** 119 computer system validation (CSV) projects, 121,586 original files (466GB)
- **Formats:** docx, xlsx, pptx (including macro-enabled formats and Office/Visio objects embedded in documents), legacy doc, xls, ppt and rtf, PDF (text and scanned), images (png, jpg, bmp, tif, HEIC …), zip and other archives, txt, csv, log, html
- **Results:**

  | Output | Excluded | Unprocessed |
  |---:|---:|---:|
  | 87,948 | 31,474 | 2,164 |

  - Excluded: exact duplicates, earlier versions of the same document with near-identical content, and temporary, system or empty files
  - Unprocessed: video, CAD, legacy Visio, XPS, password-protected documents, corrupted files, etc. (with the reason recorded)
- **Environment:** Windows 11, Python 3.12, Microsoft Office (conversion and rendering), NVIDIA GPU with 12GB (OCR)
- **Security:** all document processing (OCR, conversion, rendering) was performed only on the local PC. The originals were only read, and no external processing service such as cloud OCR was used.

## Design Principles — Save Tokens, Let the PC Do the Work

An AI coding agent (Claude Code) wrote and operated this code. However, the approach is not one in which the AI reads and edits documents one by one. The AI produced the rules and the code, while PC resources handled the processing and verification of the 120,000 files.

| Who | Responsibilities | What it sees | Resources used |
|---|---|---|---|
| **AI** | Writing rules and code, reviewing replacement maps and logo candidates, analyzing the causes of verification failures, refining code | Code, replacement-map summaries, summarized status and logs, short excerpts of flagged failures | Tokens |
| **PC** | Processing and verification of every file, OCR, rendering, comparison against the original, writing result summaries | Entire documents | GPU (OCR), CPU (parallel processing), Microsoft Office |
| **Human** | Policy decisions (what to remove and what to keep, priorities), checking samples of the results | A randomly selected subset of the results | Brief review time |

A person cannot review all of the nearly 90,000 results. The system was therefore designed so that **code verifies every file and a human checks random samples**.

This division was chosen for four reasons.

1. **Scale** — Having the AI read 466GB and 120,000 files directly would be infeasible in both cost and time. The code runs on the PC around the clock, and more workers are added to process files in parallel.
2. **Consistency** — The same rules apply identically to every file. When a rule is changed, the [final gate](docs/verification.md#final-gate-final_gatepy) re-applies the new rule to results that are already finished.
3. **Security** — All document processing takes place on this PC. No cloud OCR or external conversion service is used, and the GPU OCR server is bound to `127.0.0.1` only.
4. **Verification by code as well** — To check the document "exactly as a person sees it", the pipeline examines the page rendered by Office through OCR and logo matching, instead of having the AI look at the page.

Operating practices were also adapted to conserve tokens.

- **The AI does not look at files that pass.** It sees only failure cases and review material (replacement-map summaries and logo candidates). Once the cause of a failure is fixed in code, the final gate catches the same type of issue again across all results.
- **Status is viewed as a one-screen summary.** [`_status.py`](src/_status.py) and [`_recent.py`](src/_recent.py) are used instead of reading long logs in full.
- **Reports are also written by code.** For each project, [`make_summary.py`](src/make_summary.py) produces the result summary (counts of originals, outputs, excluded and unprocessed files, with reasons).
- **As passes continue, the AI checks in less often.** Code verification is not reduced.

## Processing Flow

```mermaid
%%{init: {"themeVariables": {"fontSize": "16px"}}}%%
flowchart LR
    subgraph P["Preparation (per project)"]
        direction TB
        A["① Copy originals<br/>originals are read-only"] --> B["② Selection<br/>exclude duplicates and earlier versions"]
        B --> C["③ Build replacement map<br/>Company A · Person A …"]
        C --> D["④ Review<br/>AI check or auto-approval after 60 min"]
    end
    subgraph Q["Processing and verification (per file)"]
        direction TB
        E["⑤ Processing<br/>replacement · image masking"] --> F["⑥ Verification<br/>text · rendered-page OCR · comparison against original"]
        F --> G["Fix if anything remains<br/>extend replacement map · forced masking<br/>→ ⑤ again"]
    end
    subgraph R["Completion (per project)"]
        direction TB
        H["⑦ Final gate<br/>re-check with latest rules · exhaustive scan"] -- pass --> J["⑧ Done<br/>result summary · move to completed folder"]
        H -. fail .-> I["Needs attention<br/>retry after code refinement"]
    end
    P --> Q -- all pass --> R
    classDef review fill:#fff4d6,stroke:#d9a400,color:#000
    classDef gate fill:#e3f0ff,stroke:#2f6fd0,color:#000
    class D review
    class F,H gate
```

All work repeated for each file is performed by code on the PC. **The AI does not read the documents one by one.** The AI is not involved with files that pass verification; only when a file fails does it see a short excerpt of the flagged portion.
The code for every stage was written by the AI, and during operation the AI was responsible only for the tasks listed under "Tasks done with AI" below.

| Stage | Tasks performed by code | Tasks done with AI |
|---|---|---|
| ① Copy originals | Copies files from the original storage to the working folder (robocopy). The originals are only read; if the storage device disconnects, copying waits and then resumes.<br>[`orchestrate.py`](src/orchestrate.py) | When the storage device stalls, identifies the cause and restarts |
| ② Selection | Removes exact duplicates with identical content hashes (SHA-1) and earlier versions of the same document (body-text similarity of 0.95 or higher).<br>[`select_files.py`](src/select_files.py) | — (handled by code alone) |
| ③ Replacement map | Scans the text and file names of all files to find companies, sites, names, servers, accounts, IP addresses, etc., and assigns the same pseudonym to the same entity. Risky keys that look like common words are removed automatically, and romanized spellings of names are also found and added.<br>[`run_project.py`](src/run_project.py) [`detect.py`](src/detect.py) [`_map_audit.py`](src/_map_audit.py) [`_roman_names.py`](src/_roman_names.py) | Finds lists of business partners and employees within the deliverables and adds them to the replacement map |
| ④ Review | Summarizes the replacement map by category and collects logo-candidate images into a single sheet. If no approval is given within 60 minutes, approval is granted automatically.<br>[`_show_map.py`](src/_show_map.py) [`_logo_candidates.py`](src/_logo_candidates.py) [`_logo_bank_add.py`](src/_logo_bank_add.py) [`_map_add_tool.py`](src/_map_add_tool.py) | Reviews the summary and candidate images, removes wrongly included keys, adds missing spellings and selects logos (without viewing the document text) |
| ⑤ Processing | Edits Office XML directly; for images, locates text with GPU OCR, masks it and matches against the logo bank. Legacy formats are converted with Office, and large PDFs and large projects are split for parallel processing.<br>[`drive.py`](src/drive.py) [`engine.py`](src/engine.py) [`processors.py`](src/processors.py) [`ocr_mask.py`](src/ocr_mask.py) [`ocr_server.py`](src/ocr_server.py) [`convert_office.py`](src/convert_office.py) [`bigpdf.py`](src/bigpdf.py) | When processing slows down or stops, finds the cause, adjusts the number of shards and restarts |
| ⑥ Verification | Re-examines the output through its text, OCR of the Office-rendered page, images within the document and comparison against the original. If anything remains, the file is reprocessed after extending the replacement map or applying forced masking; if it still remains, the file is removed from the output and recorded as unprocessed.<br>[`verify_file.py`](src/verify_file.py) [`perfile.py`](src/perfile.py) [`vecmask.py`](src/vecmask.py) | When the same type of failure recurs, examines only the flagged portion, finds the cause and refines the rules and code |
| ⑦ Final gate | Re-examines the output with code and replacement maps that changed after processing, and reprocesses any file that is caught. It also checks whether original values from the replacement map remain anywhere in the output, whether originals and outputs correspond 1:1, and whether files open correctly.<br>[`final_gate.py`](src/final_gate.py) [`verify_existing.py`](src/verify_existing.py) [`augment_and_reprocess.py`](src/augment_and_reprocess.py) [`account_missing.py`](src/account_missing.py) [`_open_check.py`](src/_open_check.py) [`ocr_verify.py`](src/ocr_verify.py) | For projects halted with "needs attention", finds and fixes the cause, then retries |
| ⑧ Done | Writes the result summary (counts of originals, outputs, excluded and unprocessed files, with reasons), cleans up working files and moves the project to the completed folder.<br>[`make_summary.py`](src/make_summary.py) [`orchestrate.py`](src/orchestrate.py) | After completion, runs a post-completion scan to find names and account IDs that slipped past the rules, and reprocesses the affected files |

## Key Techniques

1. **The same entity receives the same pseudonym**
   - Different spellings of the same company (Korean, English, abbreviations, forms with ㈜) are grouped under one label (`회사A`, "Company A").
   - Relationships such as "Person A wrote it and Person B reviewed it" are preserved, so documents remain readable after de-identification.
2. **Formats are edited directly**
   - Office files are edited directly as XML inside the ZIP container. A word split across several runs (`<w:r>`) is still found as one, and formatting is left unchanged.
   - PDFs are handled through text redaction and image replacement; images are handled by blacking out only the text boxes located by OCR.
3. **Verification as a person sees it**
   - Checking text alone misses company names inside images, logos drawn as shapes and small text in screenshots.
   - The output is therefore rendered to PDF, the rendered page is OCR'd, and the result is compared against the original to check for corruption or over-replacement.
4. **Files that do not pass are not kept in the output**
   - If anything remains, the replacement map is extended or the region is masked forcibly, and the file is processed again.
   - If it still does not pass, it is removed from the output and recorded as "unprocessed".
5. **Final gate**
   - Rules added during the work are re-applied to the project's entire output immediately before completion.
6. **High-volume processing**
   - Multiple projects run concurrently. GPU OCR is consolidated into a single shared server, and large projects are split into shards for parallel processing.
   - OCR and logo-matching results are cached.

## Quick Demo

Runs detection → replacement → verification on a single fictitious Word document. Neither Office nor a GPU is required.

```bash
cd document-deidentification
pip install -r requirements.txt
python examples/demo_docx.py
```

```
[결과 문서 글자]
시스템 밸리데이션 보고서
고객사: 회사A 사업장A
작성자: 담당자A 과장 / 검토자: 담당자B 부장
DB 서버: 서버1 (IP [내부IP삭제]), 담당 이메일 [이메일삭제]
시험 결과: 적합 (pH 7.2, 25℃, 2024-03-15) — 문서번호 VAL-2024-001

[검증] 통과
```

The output above is the program's actual Korean output: the company becomes 회사A ("Company A"), persons become 담당자A/담당자B ("Person A/B"), the server becomes 서버1 ("Server 1"), and the IP and email address are removed, while test values, the date and the document number are kept; the final line reports that verification passed.

In the original document, the company name is split inside Word into two runs, such as `가나다` + `제약㈜`, yet it was found as one and replaced. Test values, dates and document numbers remain unchanged.

## Repository Structure

```
document-deidentification/
├─ README.md                       this document
├─ requirements.txt                required Python packages
├─ .gitignore                      prevents real settings, documents and caches from being committed
├─ config/                         configuration examples (fictitious values only)
│  ├─ deid_config.example.json     example of per-project lists: client companies, sites, aliases, OCR misreadings, etc.
│  └─ targets.example.json         format example of the project list to process (_대상목록.json, target list)
├─ docs/                           7 detailed documents (see "Further Reading" below)
├─ examples/
│  └─ demo_docx.py                 demo of detection → replacement → verification on a fictitious Word document
├─ scripts/
│  └─ scan_identifiers.py          checks, before publication, that no real identifying information is mixed in
├─ tests/
│  └─ test_demo.py                 test confirming that the demo runs to completion
└─ src/                            pipeline code (39 files, ~9,000 lines) — see the table below
```

### `src/` File Guide

**The only entry point to run directly is [`orchestrate.py`](src/orchestrate.py).** The remaining files are invoked automatically during execution; only the final "Operational tools" group is run manually when needed.
"Stage" refers to the numbers in the [Processing Flow](#processing-flow) above.

| File | Function | Stage |
|---|---|---|
| **Overall control** | | |
| [`orchestrate.py`](src/orchestrate.py) | **Entry point.** Runs each project in the target list in sequence, from copying the originals to completion, and launches the shared OCR server | ①~⑧ |
| [`drive.py`](src/drive.py) | Processes one project from replacement-map cleanup through processing, verification, the final gate and the exhaustive scan (large projects are split into shards and run in parallel) | ③~⑦ |
| [`run_project.py`](src/run_project.py) | Actual implementation of the stages: file listing, replacement-map construction and per-file processing. Saves state so that processing can resume after an interruption | ③ ⑤ |
| [`select_files.py`](src/select_files.py) | Finds exact duplicates and earlier versions of the same document and builds the exclusion list | ② |
| [`deid_config.py`](src/deid_config.py) | Reads project-specific values, such as the lists of client companies and sites, from the configuration file | — |
| **Detection, replacement map and replacement** | | |
| [`detect.py`](src/detect.py) | Detection rules for identifying information (companies, sites, names, servers, accounts, IP addresses, etc.) and assignment of pseudonym labels | ③ |
| [`_map_audit.py`](src/_map_audit.py) | Finds and removes risky keys in the replacement map that look like common words | ③ |
| [`_roman_names.py`](src/_roman_names.py) | Finds romanized spellings of Korean names in the originals and adds them under the same pseudonym | ③ |
| [`engine.py`](src/engine.py) | Replacement engine: replaces text using the replacement map and regular expressions. Also finds words split across several runs in Office | ⑤ |
| [`mapfix.py`](src/mapfix.py) | Rules for adding spellings newly found during verification to the replacement map (same entity, same pseudonym; common words rejected) | ⑥ |
| **Format-specific processing** | | |
| [`processors.py`](src/processors.py) | Format-specific processors for Office, PDF and images. Also cleans up hidden names, stored file paths, macros and external links | ⑤ |
| [`convert_office.py`](src/convert_office.py) | Office automation: conversion of legacy formats (doc, xls, ppt, rtf) and PDF rendering for verification | ⑤ ⑥ |
| [`bigpdf.py`](src/bigpdf.py) | Splits PDFs with many pages into batches, processes them in multiple processes and merges the results | ⑤ |
| [`heic2jpg.ps1`](src/heic2jpg.ps1) | Converts mobile-phone photos (HEIC) to JPEG | ⑤ |
| **Images, OCR and logos** | | |
| [`ocr_mask.py`](src/ocr_mask.py) | Reads text in images by OCR and blacks out only the text boxes containing identifying information | ⑤ ⑥ |
| [`ocr_server.py`](src/ocr_server.py) | GPU OCR server shared by multiple workers (restricted to 127.0.0.1 on this PC) | ⑤ ⑥ |
| [`logo_mask.py`](src/logo_mask.py) | Matches logo-bank images at multiple scales to locate actual logos | ⑤ ⑥ |
| [`vecmask.py`](src/vecmask.py) | Finds logos drawn as shapes rather than images and replaces them with black rectangles | ⑥ |
| [`_disk_cache.py`](src/_disk_cache.py) | Cache (sqlite) that shares logo-matching results across processes | ⑤ ⑥ |
| [`en_words.txt`](src/en_words.txt) | List of common English words, used to prevent common words from being mistaken for company names | ③ ⑥ |
| **Verification** | | |
| [`verify_file.py`](src/verify_file.py) | Examines a single output file independently of the processing code: text, OCR of the rendered page, images within the document, comparison against the original, hidden names | ⑥ |
| [`perfile.py`](src/perfile.py) | Handles the loop of extending the replacement map or applying forced masking and reprocessing when verification finds remaining items | ⑥ |
| [`final_gate.py`](src/final_gate.py) | Final gate: re-examines the output with code and replacement maps changed after processing, and reprocesses any file that is caught | ⑦ |
| [`verify_existing.py`](src/verify_existing.py) | Sweeps the entire output in one pass for original values from the replacement map | ⑦ |
| [`augment_and_reprocess.py`](src/augment_and_reprocess.py) | Adds spellings remaining after the exhaustive scan to the replacement map and reprocesses only the affected files | ⑦ |
| [`account_missing.py`](src/account_missing.py) | Matches originals and outputs 1:1 and classifies originals without an output by reason | ⑦ |
| [`compare_images.py`](src/compare_images.py) | Counts how many output images are identical to the original (no masking) and how many differ (masked) | ⑦ |
| [`_open_check.py`](src/_open_check.py) | Checks that output files open correctly | ⑦ |
| [`ocr_verify.py`](src/ocr_verify.py) | Re-runs OCR on output images to check for remaining identifying information | ⑦ |
| [`state_summary.py`](src/state_summary.py) | Counts project processing records by status and error | ⑦ |
| [`make_summary.py`](src/make_summary.py) | Writes 결과요약.md (result summary: counts of originals, outputs, excluded and unprocessed files, with reasons) | ⑧ |
| **Operational tools** | Tools run manually when needed | |
| [`_status.py`](src/_status.py) | Overall status on one screen: number of projects per stage, projects in progress, pending reviews | — |
| [`_recent.py`](src/_recent.py) | Per-project completion and error counts, with error details, for the last N minutes | — |
| [`_show_map.py`](src/_show_map.py) | Summarizes the replacement map by pseudonym category (review material, generated automatically in the preparation stage) | ④ |
| [`_logo_candidates.py`](src/_logo_candidates.py) | Collects logo-candidate images, numbered, into a single sheet (generated automatically in the preparation stage) | ④ |
| [`_logo_bank_add.py`](src/_logo_bank_add.py) | Adds selected logo candidates to the logo bank | ④ |
| [`_map_add_tool.py`](src/_map_add_tool.py) | Adds spellings found during review to the project's replacement map | ④ |
| [`_reprocess_label.py`](src/_reprocess_label.py) | Removes a wrongly included key and schedules reprocessing of only the files over-replaced because of it | — |
| [`_debug_fix.py`](src/_debug_fix.py) | Runs a single file in the same order as in production (processing → verification → fix) to reproduce the cause | — |

## Further Reading

| Document | Contents |
|---|---|
| [architecture.md](docs/architecture.md) | Working-folder layout, project stages, module map |
| [techniques.md](docs/techniques.md) | What is changed and how — detection rules, Office, PDF and image processing |
| [verification.md](docs/verification.md) | Verification design — OCR of the rendered page, comparison against the original, fix loop, final gate |
| [performance.md](docs/performance.md) | Speed — shared GPU OCR server, parallel shards, caching, memory |
| [lessons-learned.md](docs/lessons-learned.md) | Pitfalls actually encountered and how they were resolved |
| [configuration.md](docs/configuration.md) | Description of configuration settings |
| [operations.md](docs/operations.md) | How to run, monitor, restart and intervene as an administrator |

## Applying It to Real Documents

Windows, Microsoft Office (Word, Excel, PowerPoint) and a GPU OCR environment are required.

1. Create a working folder.
2. Copy the contents of `src/` into `작업기록/` (work log) in the working folder.
3. Prepare the target list (`_대상목록.json`) and the actual configuration file.

Detailed instructions are given in [operations.md](docs/operations.md).

```powershell
$env:DEID_BASE   = 'D:\deid_workspace'                    # 1.원본 (originals) · 2.작업중 (in progress) · 3.완료 (completed) · 작업기록 (work log)
$env:DEID_CONFIG = 'D:\deid_workspace\deid_config.json'
cd D:\deid_workspace\작업기록
python orchestrate.py --workers 8
```

## Limitations

- **Names that match no rule may be missed.** Examples include two-character names in table cells without context and names that appear only in images. For this reason, a separate post-completion scan was run ([lessons-learned.md](docs/lessons-learned.md)).
- The rules for names, addresses and sites are tailored to Korean-language documents.
- Rendering-based verification depends on Microsoft Office (Windows only).
- The code was built for a single large-scale job and refined continuously along the way, so it is not polished like a general-purpose library. It is best read as a reference for the techniques.
