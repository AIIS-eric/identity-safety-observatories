# AIIS Identity Safety Observatories

Reproducible research code from the American Institute for Identity Safety. This repository's first release contains the standalone builder for the [National Healthcare Identity Exposure dashboard](https://americaninstituteforidentitysafety.com/observatory/healthcare).

## Reproduce the healthcare snapshot

1. Download both HIPAA CSV exports, Under Investigation and Archive, from the [HHS Office for Civil Rights public breach portal](https://ocrportal.hhs.gov/ocr/breach/breach_report_hip.jsf).
2. Run the builder with Python 3. It uses only the standard library.

~~~sh
python3 build_hhs_observatory.py active.csv archive.csv 2026-12-19 output/
~~~

The script writes `records.csv`, `records.json`, and `summary.json`. We verified a byte-for-byte match against the three published dashboard files using the original source exports. Compare the SHA-256 values in `summary.json` before attempting to reproduce the exact December 19, 2026 snapshot. New portal exports can contain revisions. The original raw exports are outside this repository.

| Source export | Rows | SHA-256 |
| --- | ---: | --- |
| Under Investigation | 691 | `ec8802cfbef9d320daffaa24d29a5e35ba4090b3767c137f9d3274bfe440ef3c` |
| Archive | 7,511 | `678c3438cc12b86c825d504a2302ce1e8de2c0a47004c45855843d15463ea646` |

The snapshot contains 8,202 report rows submitted from October 21, 2009 through November 18, 2026. Summed affected counts measure reported exposures and can overlap. The state field describes the reporting organization. Source narratives are omitted from the output.

## License

The Python builder is available under the [MIT License](LICENSE). HHS OCR is the source of the underlying breach reports. The separately archived dataset carries its own rights notice.
