# Pitfalls Encountered and Solutions

These are problems encountered in real large-scale processing. They are collected here separately because this is the most useful part for anyone undertaking similar work. All example values are fictitious.

## Corrupted Files (Office)

| Symptom | Cause | Solution |
|---|---|---|
| Word reports "file corrupted" | All XML attributes were replaced | Replace only visible text and external links |
| Excel fails to open | Text was inserted into a numeric cell `<v>` | Convert that cell to an inline string |
| Excel fails to open | Empty `<r><t/></r>` elements were created | Never create empty runs |
| Excel fails to open | A sheet name exceeded 31 characters after replacement or contained `[ ]` | Shorten it and update all references together |
| Excel fails to open | The phone-number regex altered digits inside a GUID (`x14:id`) | Exclude GUID spans from replacement |
| Excel fails to open | Internal paths in `.rels` (`printerSettings`) were also changed | Replace only external (`TargetMode="External"`) relationships |
| Excel fails to open | An external link path became `[URL삭제]` (URL removed) | Handle link paths separately |
| Excel fails to open | Custom view names collided under the same pseudonym | Append `(2)` on collision |
| PowerPoint fails to open | Unprocessable OLE objects were emptied to 0 bytes | Replace them with a valid empty CFB (1.5KB) |
| Word reports "corrupted" | UTF-16 XML parts were read and written as UTF-8 | Convert to UTF-8 for processing, then restore UTF-16 |
| `&amp;#160;` appears on screen | Numeric character references were re-escaped without being decoded | Decode the references and temporarily preserve only control characters |
| The original logo reappears during rendering | Word loads internet image links (`r:link`) | Delete the relationship together with its rId attribute |
| rtf result is corrupted in Word | The rtf was converted with the Excel converter (only the extension was .docx) | Format-to-converter table + check of the result type + type check in verification |
| PowerPoint conversion error | Concurrent use of the single PowerPoint instance | Lock for PowerPoint conversion |
| Word does not open the file | Path length near 260 characters | Copy to a short temporary path before conversion |
| Conversion stalls for hours | Password prompt for a password-protected Office file (extension .docx) | Detect password-protected documents in advance and mark them unprocessed immediately |
| A pptx with embedded fonts whose embedding permissions restrict editing cannot be saved as PDF | PowerPoint opens it read-only because of the embedded fonts | Render from a copy without the embedded fonts |

## Over-Replacement (Common Words Altered)

Automatic detection and automatic augmentation ruin hundreds of files the moment they mistake a common word for identifying information. Verification by comparison against the original caught most cases, but because that comparison is weaker for PDF and zip files, these were checked separately.

- **Common words entered as person keys**
  - Some 3-character word fragments became keys because they looked like names.
    - The first 3 characters of business terms (e.g., "○○유" from "○○유형" (○○ type))
    - Office names (○○실), department names (○○팀, team)
    - Title words: the spaced-out `조 작 법` (operating procedure)
  - → Blocked with a stop-word list, a statistical filter on particle ratios, and tail rules (…팀 team, …구분 category, …번호 number).
- **English common words entered as company keys**
  - When verification treated the word preceding `… Co., Ltd` as a company and augmented the map, words such as `Control`, `Testing` and `Label` became company keys.
  - → An English word list is used to reject single-word company keys that are common words.
- **Matches inside words**
  - Long English keys matched inside other words (e.g., the supplier key `Point` inside `Pointer`).
  - → Keys that can form part of an English word require an alphabetic boundary.
  - Korean name keys also matched inside compound words or across spaces (e.g., `정기점` inside `정기점검` (periodic inspection)).
  - → A context rule replaces name keys only when they are followed by a particle or an honorific.
- **Common words identical to site names**
  - Some place names are also used as common words (e.g., the site "보람" and "보람 있다" (to be rewarding)).
  - → For such keys only, a dedicated regex that considers the surrounding context is defined in the configuration.
- **Re-replacement of labels**
  - The `XYZ` in `담당자XYZ` (Staff member XYZ) matched another company's abbreviation key and became `담당자회사C` (Staff member + Company C).
  - → Text inside labels that have already been inserted is not replaced again.
- **Removals ignored**
  - When the same key appeared in both the removal list and the addition list, the addition won.
  - Keys differing only in letter case survived.
  - → Removal now always wins, and comparisons ignore case and spacing.
- **Revived keys**: A shard process running old code reinserted a removed common word under a new label. → The removal list is checked on every augmentation path (per-file augmentation, shard merging, large-PDF chunks).
- **Bulk-list runaway**
  - An entire column (thousands of rows) of an Excel master list was expanded into person keys. This exhausted the per-shard label number ranges, and the process crashed.
  - → Conditions were imposed on the ratio of name-shaped values, the ratio of known names, and a count limit, and fallback labels were prepared for when a number range is exhausted.

## Missed Items (Identifying Information Not Replaced)

- Names split across multiple runs in a paragraph: combined-run replacement.
- Tracked-change deleted text split into one-character runs: combined replacement applied to deleted text as well.
- Names split by a line break in a table cell (`Gil⏎dong`): the split fragments are added with the same label.
- Company names split into two paragraphs within a text box (`Ganada ⏎Pharm`): in the result XML, the label is placed in the first fragment and the remaining fragments are emptied.
- Hidden locations:
  - Comment authors, Excel `persons`, shared-workbook users, custom view names
  - PPT comment authors, Word `people.xml`
  - Save paths (`absPath`), paths in image descriptions
  - PDF digital-signature fields
- Numbering-format text (`GANADA-%1`) and Excel header format codes (`&15Ganada`)
- Misreads in the OCR of the rendered page:
  - The employee ID `E1204567` read as `E12o4s67` (0→o, 5→s): matched after normalizing confusable characters.
  - OCR misread variants of client names: a regex in the configuration.
- An entire e-mail user name was first replaced as a company key, so the e-mail rule was skipped: when a regex match fully encloses a key match, the regex wins.
- Coincidental matches across line boundaries are ignored only in Office files, because a password split by automatic line wrapping in a PDF cell (`Pass12⏎3!`) is a real value.
- Result cache of large-PDF chunks: chunks that finished earlier do not know about keys found later by other chunks. Therefore, after merging, only the chunks in which the check found remaining text were reprocessed.
- **The hardest cases were names outside the rules.** Examples include table cells without context, two-character names, names without a surname, and account IDs derived from names. Locating the employee and business partner master lists within the deliverables and adding them to the replacement map first proved most effective.

## OCR and Images

- Converting a transparent PNG directly to RGB turns it entirely black. OCR and logo matching then both fail, and the logo remains.
- When a large screen capture is shrunk onto a page, the text seen by the OCR of the rendered page becomes 7–10px high.
  - Misreads then coincidentally matched replacement-map keys, producing a repeated cycle of "masked, yet flagged again".
  - → For a flag on small text, only that region is re-rendered at 3× resolution, and the flag is accepted only if it remains visible at high resolution.
- A pitfall arose in which, after partial masking, OCR read the remaining characters as different characters and the file passed verification. → Result images were also sampled for visual inspection.
- For cropped (`srcRect`) large captures, the downscaled version did not resemble what appears on the page, so mapping rendered-page coordinates to image coordinates failed. → On failure, the whole image is matched at its original scale.

## Regular Expressions and Performance

- An e-mail regex without a leading boundary stalled for hours on digit strings hundreds of thousands of characters long. → A lookbehind condition and a length limit were added.
- Searching for over 1,000 keys with a single giant regex took 6ms per call and stalled for minutes on large XML parts. → A bigram prefilter was introduced.
- For stalled processes, `py-spy dump --pid` showed immediately where they were stuck.

## Operations

- **Treat the source storage device as read-only.**
  - USB external storage repeatedly stalled in a "device not ready" state during bulk reads.
  - In that state, WMI and PowerShell stalled as well, and at one point a large archive was corrupted by lost writes.
  - → The originals were copied locally for processing. Storage checks were run as separate jobs with time limits, and archived results were verified by hash.
- **Blue-screen reboots** were anticipated. A scheduled task restarts the pipeline automatically at logon, but it does not start if the pipeline is already running or a `_stop` file exists.
- **Process cleanup**
  - Forcibly terminating a worker (drive) leaves orphaned process-pool children and COM-launched Office instances.
  - The orchestrator launches a new worker within 3 seconds, so a blanket "kill all remaining processes" also kills the newly launched ones.
  - → Only orphans were selected and terminated.
- **Temporary files**: Copies of the originals remain in the rendering and conversion temporary folders. When the work is done, only the files the pipeline itself created are removed. The shared `%TEMP%` must not be wiped wholesale.
- **Caches also contain document text.** The OCR cache, copies of the replacement map and backups are deleted when the work is done.
- **Every rule change causes the final gate to re-verify everything.** Thanks to the caches this takes only a few seconds per file, but it proved better not to change the code often unless there was a real defect.
