# Configuration

Values that differ from project to project (client companies, sites, aliases, OCR misread variants) are kept not in the code but in a JSON configuration file. `src/deid_config.py` searches for it in the following order.

1. The file designated by the environment variable `DEID_CONFIG`
2. `config/deid_config.json`: the real values. It is listed in `.gitignore` and is therefore never committed.
3. `config/deid_config.example.json`: fictitious example values

**A configuration file containing real values must be handled at the same sensitivity level as the original documents.** The list of client companies is itself identifying information.

## Keys

| Key | Format | Purpose |
|---|---|---|
| `known_org_groups` | `[[canonical_name, [aliases…]], …]` | Client and partner companies. All aliases (Korean, English, abbreviations, ㈜ (Co., Ltd.) forms) receive the same `회사X` (Company X) label |
| `third_party_orgs` | Same format | Other companies that may appear in documents (business counterparties, suppliers). Only spellings without spaces are matched, to avoid sentences such as "하나 제약 조건" ("one constraint", in which 하나 제약 could also be read as a company name) |
| `same_group` | `{dummy_key: canonical_name}` | Merges entries that refer to the same company but are listed separately |
| `known_sites` | `[site…]` | Sites (place names). Labeled `사업장X` (Site X) |
| `site_aliases` | `{site: [English or spaced forms…]}` | Spelling variants of site names |
| `confirmed_names` | `[name…]` | Names that the name-detection rules (e.g., rare final syllables) would exclude but that belong to real people |
| `partner_brands` | `{company: [brand…]}` | If a company key exists, its brand spellings also receive the same label |
| `customer_substr` | `[string…]` | URLs and host names containing any of these strings are treated as internal addresses |
| `client_prefix_regex` | Regex | English prefix of client company names. Exempt from the English common-word check (accepted as a key even if the client name looks like an English word) |
| `customer_name_regex` | Regex | Pattern used in verification to catch variants of the client name (e.g., `Ga-nada`) |
| `group_alias` | `{"regex", "rep"}` | Maps short forms that refer to the whole group to the group's canonical name |
| `short_key_negative_tail` | `{two_char_key: "(?!…)"}` | Characters that must not follow a two-character key (where the key is the beginning of a common word) |
| `short_key_followers` | `[word…]` | Words that may directly follow a two-character key while it is still accepted as the key (e.g., `제약` (pharmaceutical)) |
| `short_key_patterns` | `{key: regex}` | Dedicated regex for short keys that overlap with common words |
| `ocr_misread_regex` | Regex | Forms in which OCR misreads the client name (treated as the company name in image checks) |
| `id_substrings` | `[string…]` | Substrings (lowercase) that mark image text as identifying information |
| `fuzzy_exact_only` | `[string…]` | Company spellings for which approximate matching is disallowed (those differing from a common word by one character) |
| `extra_id_terms` | `[string…]` | Other identifying strings to be masked in images |
| `logo_terms` | `[string…]` | Text used in logos. If it appears in image or rendered-page text, that text box is masked, and verification flags it as 'logo-term' |
| `kr_fuzzy_benign` | `[word…]` | Common words that differ from a company name by only one character |
| `vis_benign_words` | `[word…]` | Common words that contain a name key in rendered-page checks (e.g., `정기점검` (periodic inspection), which contains the name key `정기점`) |
| `id_substr_benign` | `[string…]` | Common words that match the substring rule by coincidence |

## Other Operational Settings

| Location | Content |
|---|---|
| Environment variable `DEID_BASE` | Working folder |
| Environment variable `DEID_OFFICE_SLOTS` | Number of concurrent Word/Excel conversions (default 4) |
| Environment variable `DEID_REVIEW_WAIT_MIN` | Minutes of review wait before automatic approval (default 60) |
| Environment variables `DEID_SHARD_MIN` / `_PER` / `_MAX` | Sharding thresholds (1000 / 350 / 6) |
| Environment variable `DEID_BIGPDF_WORKERS` | Degree of parallelism for large-PDF chunks (default 3) |
| `작업기록/_ocr_sess.txt` (work records) | Number of GPU sessions on the OCR server |
| `작업기록/_ocr_mem.txt` | GPU memory limit per session (MB) |
| `작업기록/<project>/_shard_n.txt` | Forces the number of shards for that project |
| `작업기록/<project>/_shard_max.txt` | Upper limit on the number of shards for that project |
| `src/_logo_templates/` | Logo template PNGs and `bank.json` (list of logo dhashes). Not committed, because it contains real logos |
| `src/en_words.txt` | List of common English words (built from public documents) |
