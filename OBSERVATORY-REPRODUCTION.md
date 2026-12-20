# Reproducing the December 19, 2026 observatory snapshots

These are the original dated calculation scripts used by the American Institute for Identity Safety. Start in an empty working directory. Copy the relevant builders into its `scripts/` folder, since the scripts resolve inputs relative to the directory above `scripts/`. They write results into that working directory. The repository MIT license covers the AIIS source code.

## Identity Exposure Observatory

Install Python 3 and `openpyxl`. Retrieve the historical input files identified by `sourceHashes` in the [national summary](https://americaninstituteforidentitysafety.com/observatory/national/2026-12-19/summary.json) and the [industry summary](https://americaninstituteforidentitysafety.com/observatory/industry/2026-12-19/summary.json). Add the corresponding files under `public/observatory/`, preserving the state snapshot subdirectory and filenames. Create a `lib/` output directory. Download the Census workbook named in the national summary.

~~~sh
python3 scripts/build-national-observatory.py /path/to/SCPRC-EST2026-18+POP.xlsx
python3 scripts/build-industry-observatory.py
~~~

The industry JSON and CSV rebuilt byte for byte. The national population, filing trends, match counts, exclusions and window sensitivities matched. Oregon's later placeholder-date flagging changed one input fingerprint. Historical candidate-name examples can differ in representation. The DOI archive covers aggregates. State filings and candidate groups are not counts of distinct incidents or people.

## Scam Observatory

Install Python 3, `pandas`, `openpyxl`, and Poppler's `pdftotext`. Download the dated archive from the [Scam Observatory](https://americaninstituteforidentitysafety.com/scam-observatory). Copy its `ranking-inputs/` files into your `derived/` directory. Use the two Census inputs named in the rankings builder and save them under `raw/census/` with the expected filenames. Save the [2025 FBI IC3 annual PDF](https://www.ic3.gov/AnnualReport/Reports/2025_IC3Report.pdf) under `raw/ic3-national/` with a filename matching `2025*annual*pdf`.

~~~sh
python3 scripts/build_state_scam_rankings.py
~~~

The builder reproduced every published metric, benchmark and rank across 50 states and the unranked District of Columbia. It writes the ranking CSV, JSON, matched Census denominators and historical FTC state-rate table under `derived/`.

`build_dashboard.py` is the original dashboard baseline builder. It uses the normalized annual input tables named in the script and FTC Sentinel table ZIPs under `raw/ftc-sentinel-data/`. The code alone is not a complete bundle of dashboard inputs. The separately transcribed 2025 national figures are documented with FTC primary-source URLs in the public dashboard snapshot. The dataset archive omits BBB extracts and raw complaints. All source definitions and vintages remain separate.
