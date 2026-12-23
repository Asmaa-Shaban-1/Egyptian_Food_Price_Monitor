# Monthly refresh and retry plan

This is a deployment plan, not an installed scheduled task. The submitted snapshot is frozen for the offline defense.

## Windows Task Scheduler

- Trigger: day 10 of every month at 09:00, **Africa/Cairo local time**. Windows zone: Egypt Standard Time; let Windows apply daylight-saving rules.
- Program: the absolute path to the project's `.venv\Scripts\python.exe`.
- Arguments: `-X utf8 src/pipeline.py --offline`.
- Start in: the absolute project directory; do not run from `src/`.
- Run only one instance. Stop after 30 minutes. Record the process exit code.
- Restart on failure every 15 minutes, at most 3 retries. A nonzero exit code means failure; inspect `logs/pipeline.log` before a manual retry.

## Data refresh procedure

1. Keep the submitted directory unchanged. Copy it to a new dated working directory (for example, `refresh_2027-01-10`) before refreshing.
2. Adjust `date_range.end` to the last completed month. Preserve the instructor's approved window if one has been assigned.
3. Use `src/asmaa/download_fao.py --help` for the verified FAO collection command. The downloader records public response bytes, URLs, retrieval times and hashes. Existing CSV exports remain original evidence.
4. For new World Bank data, preserve the entire previous raw directory and manifest as one release. In the new working copy, retain the FAO and Wikipedia snapshots and their manifest records. For an expanded year window, World Bank uses new filenames; collect them with the intended date range and page size. If the same window needs revised values, use a separate acquisition copy and manifest rather than overwriting its cache. Never overwrite an existing snapshot or edit a hash to hide a change.
5. Retain the cached Wikipedia page for ordinary reruns. On an intentional reference refresh, collect into a fresh dated copy: the scraper checks robots.txt, uses a contact User-Agent, and waits at least one second.
6. Review new series, country labels and unit conversions before activating a new FAO export or changing source selection. A freshly downloaded API response is not automatically treated as an original manual CSV export.
7. Run `python -X utf8 src/pipeline.py --offline`, inspect all validation results and six figures, and reconcile row counts. Update README counts when the approved dataset changes.
8. Publish only after all checks pass; retain the previous release, its manifest and logs for rollback. Never replace a valid release with a failed run.

## Failure handling

- HTTP requests: configured timeout 30 seconds; up to 3 attempts with exponential backoff (2, 4 seconds before the next attempt). HTTP errors remain visible in logs.
- Missing cache or changed raw hash: stop immediately; restore the correct snapshot from a trusted copy. Do not regenerate the manifest around modified bytes.
- Schema change, ambiguous place match or failed validation: retain rejected rows and diagnosis; the owner reviews the change before the next publication.
- A stopped source may be replaced only with an equivalent public source; document the reason and defects in the source evaluation.

The monthly offline job validates/rebuilds the selected release. Acquisition of a new release is a reviewed step; the frozen submission is not silently updated.
