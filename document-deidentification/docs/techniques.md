# Processing Techniques

All company, person and server names in the examples are fictitious.

## 1. What Is Replaced and What Is Retained

| Type | Replacement form | Example |
|---|---|---|
| Client companies, partner companies and business counterparties | `회사A`, `회사B` … (Company A, Company B; every spelling of the same company = the same label) | 가나다제약㈜ (Ganada Pharmaceutical Co., Ltd.), Ganada Pharm, GND → 회사A |
| Sites | `사업장A`, `사업장A 공장` (Site A, Site A plant) | 보람 공장 (Boram plant) → 사업장A 공장 |
| Person names | `담당자A` … (Staff member A; Korean, romanized and spaced-out forms all receive the same label) | 홍길동 (a Korean name), Hong Gil-dong, 홍 길 동 → 담당자A |
| Server and equipment names | `서버1`, `장비A` (server and equipment labels) | ganadadb01 → 서버1 |
| Accounts | `사용자1` (user label) | hong.gd → 사용자1 |
| E-mail, URL, address, phone | `[이메일삭제]` `[URL삭제]` `[주소삭제]` `[전화번호삭제]` (e-mail / URL / address / phone number removed) | |
| Internal/external IP | `[내부IP삭제]` `[IP삭제]` (internal IP removed / IP removed) | 192.168.10.25 → [내부IP삭제] |
| Passwords and secrets in connection strings | `[비밀정보 삭제]` (secret removed) | |
| Logos, signatures, seals | Black box | |
| **Retained** | Test values, settings, units, dates, document numbers, public product names, standard terms | pH 7.2, 2024-03-15, SAP, Oracle, GMP |

The label scheme preserves the relationships of "who did what". For example, the fact that 담당자A authored a document and 담당자B reviewed it is retained, so the documents remain readable after de-identification.

## 2. Automatic Construction of the Replacement Map (detect.py)

All files of a project (including file names) are scanned to collect candidates, and `MapBuilder` assigns labels.

- **Companies**
  - The list of known companies in the configuration and their aliases (Korean, English, abbreviations, ㈜ (Co., Ltd.) forms) are used.
  - Names carrying the markers `㈜X`, `(주)X`, `주식회사 X` or `X(주)` (all meaning "X Co., Ltd.") are also detected in the documents. Generic words such as 회사 (company), 고객 (customer), 협력사 (partner) and 시스템 (system) are excluded.
- **Sites**: Known sites and their English spellings (`Ga-on`) are used. Names with suffixes such as `○○공장` (plant), `○○캠퍼스` (campus) and `IDC` are grouped under the same site.
- **Person names (Korean)**
  - Candidates are filtered with a list of surnames, a list of given-name syllables, and stop words (several hundred job titles, department names and common nouns).
  - Context rules are applied:
    - `작성자: X` (Author: X), `성명 X` (Name X)
    - `X 과장` (Manager X), `X님` (Mr./Ms. X)
    - Names standing alone in a table cell
    - Spaced-out names (`홍 길 동`)
    - Cells holding names in Chinese characters
  - When building the replacement map, a statistical filter excludes from names any 3-character words to which particles are frequently attached. For example, if `X을`/`X를` (object particles) account for 40% or more, the word is treated as a common word.
- **English and romanized names**
  - Capitalized words following signature markers (`Prepared/Reviewed/Approved by`, `Author:`) are detected.
  - Romanized Korean names are identified with a surname romanization table and syllable regexes.
  - For each Korean name key, romanization candidates (surname spellings × syllable spellings) are searched for in the originals and added with the same label (`_roman_names.py`).
- **Servers and hosts**
  - Names of the form `…srv`, `…db`, `…app` or `…web` are detected.
  - Values following name tags such as `Server name: X` or `서버명: X` (server name) are detected.
  - Sibling hosts sharing the same prefix and differing only in number are also detected.
  - Standard names such as SQL Server and SAP component names are excluded.
- **Accounts and passwords**
  - Values following `User ID:`, `Login:` or `계정:` (account) are detected. Generic accounts such as admin and root are excluded.
  - Values following `Password:` are detected. Date- and time-shaped values are excluded, and connection strings are cut at `;`.
- **Regex rules** (`engine.DEFAULT_REGEXES`)
  - E-mail addresses, domestic and international phone numbers (`+82(0)10-…`)
  - All private IPs and external IPs. Version numbers (`11.2.0.4`) and section numbers (`1.10.2.2`) are filtered out as non-IPs.
  - Internal URLs and UNC paths, addresses, business registration numbers, MAC addresses

## 3. Replacement Engine (engine.py)

The key requirements are to remain fast even when the replacement map grows to thousands of entries and to leave common words intact.

- **Fast candidate filtering**
  - A dictionary of normalized bigrams is built for each key, so that only keys that can actually occur in a given text are selected and searched with a partial regex.
  - This is about 70× faster than the earlier approach of searching for over 1,000 keys with a single giant regex. Identical results were confirmed by comparing 70,000 cases.
- **Boundary rules** (preventing over-replacement)
  - English keys of 4 characters or fewer are replaced only at alphanumeric boundaries (so that `PAN` is not replaced inside `PANEL`).
  - English keys of 5 or more characters that can form part of an English word require an alphabetic boundary. For example, the supplier key `Point` must not be replaced inside `Pointer`. The decision uses the English word list `en_words.txt` (about 23,000 words).
  - A 3-character Korean name key inside a word is replaced only if it is immediately followed by a particle or an honorific. This prevents `정기점` inside `정기점검` (periodic inspection) from being replaced as a name.
  - Two-character Korean company or site keys are replaced only when not preceded by Hangul or when followed by `공장` (plant), `캠퍼스` (campus), `사업장` (site) or similar. Short keys that overlap with common words have dedicated regexes in the configuration.
  - Text inside GUIDs (`{8-4-4-4-12}`) is never touched, because doing so breaks Excel's internal IDs.
- **Tolerance for spelling variants**
  - 0–2 spaces (including `\xa0`) are allowed between the characters of a name.
  - Multi-word English keys allow 0–3 separator characters (`Ganada - Pharm`).
  - Keys combining English and Korean allow 1 space between the two parts.
  - Equipment-ID forms (`E1234567`) allow intervening spaces and hyphens.
- **Prevention of double replacement**: Text inside a label already inserted (`담당자ABC`) is not replaced again even if it matches another key (`ABC`).

## 4. Office Documents (processors.py)

Office files are ZIP packages of XML files. Opening and saving them with a library can alter formatting, so **the XML is edited directly**.

- **Combined-run replacement**
  - Word stores a single word split across several `<w:r>` elements because of formatting and spell checking.
  - The text of a paragraph's runs is therefore concatenated for searching, and the replaced text is redistributed according to the original run boundaries.
  - Concatenation stops at line-break elements (`w:br`, `a:br`), because joining across them would produce spurious matches spanning lines.
- **Easily overlooked text**
  - Headers and footers, text boxes (nested paragraphs processed innermost first), charts, shapes, comments
  - Tracked-change deleted text (`w:delText`) and deleted field codes (`w:delInstrText`)
  - Numbering-format text (`<w:lvlText w:val="GANADA-%1"/>`)
  - Excel header and footer format codes (`&15Ganada…`)
- **Hidden names and paths**
  - Comment authors, shared-workbook users, custom view names, and author/last-modified-by fields (core.xml) are replaced with the same pseudonym (`사용자N`, User N) whenever the name is the same within a file.
  - Save-folder paths (`x15ac:absPath`), original paths in image descriptions, and hyperlink paths are deleted.
- **Only visible attributes are replaced.** If all XML attributes are replaced, Word cannot open the file. For external links, only `TargetMode="External"` relationships are replaced.
- **Excel-specific handling**
  - Text placed in a numeric cell (`<v>`) prevents the file from opening, so such cells are converted to inline-string cells.
  - Long IDs stored in exponential notation (2.86E+19) are matched according to Excel's 15-digit display precision.
  - If replacement makes a sheet name exceed 31 characters or introduces forbidden characters (`[ ]`), the name is shortened and all references are updated together.
  - If an external link path becomes `[URL삭제]`, Excel cannot open the file, so such paths are handled separately.
- **Other**
  - Macros (VBA) are removed, because they are an area that cannot be inspected.
  - Unprocessable OLE objects are replaced with a valid empty CFB. If they are emptied to 0 bytes, PowerPoint cannot open the file.
  - UTF-16 XML parts are converted to UTF-8 for processing and then restored to UTF-16.
  - External links that load images from the internet (`r:link`) are deleted together with their relationships and attributes. If left in place, the original logo would be reloaded during rendering.
- **Legacy formats (doc/xls/ppt/rtf)**
  - These are converted to OOXML via Office COM and then processed.
  - The type of the converted result is checked, for example to prevent an rtf from being converted into an Excel document.
  - Password-protected documents stall at the password prompt, so they are immediately marked unprocessed.

## 5. Images (ocr_mask.py, logo_mask.py, vecmask.py)

- **OCR masking**
  - Text boxes are located with RapidOCR (ONNX Runtime, GPU) and a Korean recognition model.
  - Only boxes containing identifying information are blacked out; test values, field names and ordinary on-screen text are left intact.
  - When only part of a line must be masked, the position is estimated by weighting character widths as 1 for Hangul and 0.55 for other characters.
- **Handling OCR misreads**
  - Alphanumeric keys of 3–5 characters are matched after normalizing confusable characters: `0↔O`, `1↔l↔I`, `5↔S`, `2↔Z`.
  - Typical OCR misread variants of client names are kept as regexes in the configuration.
  - Korean strings of 4 or more characters are treated as matching when they differ by at most one character (looked up through a prebuilt index).
- **Logos**
  - Logo templates are matched at 13 scales. Any location where either the intensity correlation (0.80 or above) or the edge correlation (0.70 or above) reaches its threshold is treated as an actual logo position and masked.
  - Logo candidates are collected automatically from images that recur across multiple documents or that are used in headers and masters; they are then selected in the review stage and added to the bank (in this work, the selection was made by AI).
- **Difficult images**
  - Transparent-background PNGs are composited onto a white or black background, depending on the brightness of the opaque pixels, before recognition. A direct conversion to RGB turns them entirely black.
  - Bitmaps inside EMF/WMF files are redrawn smoothly before recognition.
  - Rotated scans are re-recognized at 90° or 270° based on the proportion of vertical text.
  - Images that cannot be parsed (corrupted PNGs) are blacked out entirely.
- **Vector-shape logos**: Logos drawn as groups of freeform shapes rather than as images are located by pairing them with the position and size flagged in the rendered-page check, and are replaced with black rectangles of the same size (including the Word VML fallback).
- **Specific screen regions**
  - In ERP screen captures, the header of the main menu is where the company database name and the logged-in user are printed in small type. It is therefore masked separately by a positional rule.
  - `User: <employee_id>` in window titles is masked in the same way.

## 6. PDF

- On pages with a text layer, text is removed with PyMuPDF redaction and the label is written in its place. Images within the page are masked by OCR.
- On rotated pages the rendering coordinates differ from the text coordinates, so masking is performed after transformation with the rotation matrix.
- Scanned PDFs are processed by OCR of entire pages. PDFs with a corrupted page tree are rebuilt as 200dpi images before processing.
- Digital-signature fields are not part of the page content and are therefore not removed by redaction. The widgets are deleted and replaced with black boxes.
- Large PDFs (120 pages or more) are split into 40-page chunks, processed and verified by 3 processes, and then merged (`bigpdf.py`). Processing a scan of over 1,000 pages in a single process required more than 13GB of memory and tens of hours.

## 7. Other Formats

- **zip**: Each contained file is processed and verified under the same rules, and the archive is then rebuilt. File names are replaced as well. tar, 7z, rar and egg archives are extracted and repacked as zip.
- **Text**
  - CP949 and UTF-8 are distinguished.
  - Logs mixing CP949 and Windows-1252 within one file are processed while preserving the original bytes as they are (surrogateescape).
- **HEIC**: Converted to JPEG with the Windows HEIF extension before processing (`heic2jpg.ps1`). EXIF and GPS data are not carried over.

## 8. Selection (select_files.py)

- **Exact duplicates** (identical SHA-1): only one copy is processed. The file to keep is chosen by preferring, in order, a location outside old/backup folders, the most recently modified copy, and the shorter path.
- **Earlier versions**: markers such as versions, dates, `최종` (final) and `수정본` (revised) are stripped from file names to group copies of the same document. Earlier versions whose body-text word similarity to the latest version is 0.95 or higher are not processed.
- Excluded files and the reasons are recorded in `_select.json` and also written to the result summary.
