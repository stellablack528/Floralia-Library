# Floralia Botany Lookup

Search 1,000 plants by Chinese, English, or scientific name. Narrow results by family or genus and read citations from 42 curated folios. Use Python 3.10+ in an agent session with script execution. Query data is embedded in `scripts/query.py` and all lookup operations run offline.

```sh
python query.py "Camellia japonica" --field latin --match exact --lang both --limit 3 --json
```

Results reflect the bundled snapshot. Botanical fields are empty where no corresponding published facts were available. Image identification is outside the text lookup's scope. License and data credit are in `LICENSE` and `RIGHTS.md`.
