# Verification Design

A record from the processing code stating that something "was replaced" cannot be trusted on its own. In practice, there were cases in which files appeared "completed" while items such as the following remained.

- Logos inside EMF images
- English company names
- Names in signature blocks
- User names in small screen captures

The verifier (`verify_file.py`) therefore inspects files **independently of the processing code**, using as its criterion **what a person sees when opening the file**.

## Per-File Checks

| Check | Method | What it catches |
|---|---|---|
| text | Concatenates and inspects the text of every XML part (headers, footers, shapes, charts, comments, document properties, embedded documents), the PDF text layer, and text files | Original values in the replacement map, known variants of company and site names, name contexts, addresses, e-mail addresses, IPs, phone numbers, passwords |
| visual | **Renders Office files to PDF** with Office and applies **OCR of the rendered page + logo matching** to pages containing images or shapes. Flags on text less than 16px high are confirmed by re-rendering that region alone at 3× resolution | Identifying information in images, shapes, vector logos and small captures |
| media | OCR + logo matching of each image in the document at its original resolution | Large captures shrunk onto a page |
| orig | **Comparison against the original**: compares the result text with the "expected text" obtained by applying the replacement map to the original | Over-replacement (common words altered), document damage, missed replacements |
| meta | Hidden locations such as comment authors, shared-workbook users, custom view names and save paths | Identifying information not visible on screen |
| type | Checks the result format (e.g., a `.docx` whose body is not in `word/`) | Conversion failures |

There are three exceptions to the visual check.
- For PDFs and image files, entire pages and images are processed by OCR.
- For pure-data Excel files without images, shapes or charts, the screen is simply the cell text, so rendering is skipped and the text check and comparison against the original are used instead.
- For files that Office cannot open even in their original form, there is no rendered screen, so the check is replaced by inspecting all XML text and every image in the document.

A comparison against the original that treated legitimate differences as failures would be unusable. The following cases are therefore regarded as normal.

- A key split across runs and replaced
- A key embedded between tracked-change deleted characters
- A key that was simply deleted, where the only remaining fragments are other keys

Each of these legitimate differences was turned into a rule. As a result, the comparison now catches over-replacement precisely, without flagging these normal differences.

## Fix Loop (perfile.py)

```
process → verify ─ pass → keep as result
          └ flagged → fix by cause → reprocess → re-verify (3 rounds by default, up to 7 if new keys keep appearing)
                                              └ still remaining → delete result, record "verification failed" (unprocessed)
```

Fixes by cause:
- **Company names, person names or addresses remaining as text** → added to the replacement map (reusing the existing label for the same entity). However, English common words, keys on the removal list, and keys that already contain a label are rejected, because a common word entered as a company name would damage hundreds of files.
- **Caught in an image inside the document** → the corresponding region of that image is force-masked. If the same image is flagged again after the region has been masked, the entire image is masked.
- **Caught only on the rendered page** → images in the rendered PDF are paired with the original images by dhash and template matching to find the coordinates in the original image, and that location is masked. Freeform-shape logos are replaced with black rectangles of the same size.
- **Keys split across lines in table cells or text boxes** → in the result XML, the label is placed in the first fragment and the remaining fragments are emptied.
- **Excel name lists** → in columns containing known names, all name-shaped values are added as person keys at once, subject to a ratio condition and a count limit.

In addition, two checks are performed during processing (checkpoint).
- Every 5 files: the previous 5 files are re-verified with the replacement map as it has grown in the meantime, because a name found in a later file may also appear in earlier ones.
- Every 10 files: comparison images (`_checkpoints/`) placing the first pages of the original and the result side by side are generated for visual inspection.

## Final Gate (final_gate.py)

The verification rules were reinforced dozens of times during the work. Results completed before a rule change had passed only under the old criteria.

- Each result record stores the **code version at processing time** (hashes of the processing and verification code and of the logo bank) and the **replacement-map fingerprint**.
- Immediately before a project is marked complete, every result for which either of the two differs from the current state is re-verified under the current rules.
  - Office: text, images inside the document, comparison against the original
  - PDF and images: page OCR
  - zip: each contained document
- Results that fail are reprocessed. If reprocessing enlarges the replacement map, this is repeated up to 3 times.
- The gate **always runs in a new process**, because a process that is already running holds the code that was current when it started.
- If failures remain, the project is not moved to the completed folder (attention). After the code has been improved, `_retry` reprocesses only the failed files.

## Exhaustive Project Check

When a project is finished, all of its results are checked again.

1. **Exhaustive replacement-map check** (`verify_existing.py`): checks whether any original value from the replacement map remains in any text or in any file or folder name of the results. If so, the map is augmented and only those files are reprocessed (up to 2 times, `augment_and_reprocess.py`).
2. **Reconciliation of missing files** (`account_missing.py`): maps each original path through the replacement map to match results 1:1, and classifies originals without a result by reason (excluded, unprocessed, failed).
3. **Image comparison, open check, and OCR re-check of result images.**
4. **결과요약.md** (result summary): the code writes the numbers of originals, results, excluded files and unprocessed files, together with the reasons. Original identifying values are not written.

## Post-Completion Scan

To find types of information that the pipeline rules did not catch, a separate scan was run over the finished results.

- Names in table cells without context: employee numbers and names in staff lists, person-in-charge columns in WBS documents, and the like
- Vendor contact names immediately preceding phone-number placeholders
- English names in logs and audit trails, account IDs derived from names (`gd.hong`), employee numbers in audit logs
- Two-character names and names without a surname

The names found were compiled into additional per-project replacement maps. Copies of the results were reprocessed, and only those that passed both the comparison against the original and the rendered-page verification replaced the existing results.

This experience yielded a lesson: **even the verifier cannot catch names it does not know**. When name lists (employee master, business partner master) exist within the deliverables, locating them first and adding them to the replacement map was the most effective measure.
