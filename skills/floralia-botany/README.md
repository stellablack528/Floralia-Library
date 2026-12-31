# Floralia Botany

An offline lookup for the 1,000-species Floralia atlas and its 42 curated folios. Copy this folder or extract the ZIP into a directory of your choice. Python 3.10+ is sufficient on Windows, macOS, and Linux.

```sh
python scripts/query.py "lily of the valley" --lang en --limit 3
python scripts/query.py "Camellia japonica" --field latin --match exact --json
python scripts/query.py "Rosaceae" --field family --limit 10 --lang both --json
```

Use `python3` where that is your Python 3 command. Paths with spaces or non-ASCII characters can be quoted as usual. The CLI reads the bundled data relative to the script, so it can run from another directory. Query and redirected output support UTF-8. Search considers all three name languages regardless of `--lang`; language selection affects the returned descriptions. `--match fuzzy` ranks exact, prefix, substring, and approximate matches in that order. `--match exact` restricts results to normalized exact matches. `--limit` accepts 1–100 and defaults to 10. JSON output contains the total count before limiting results.

| Exit code | JSON status |
|---:|---|
| 0 | `ok: true`, with `results` |
| 1 | `no_match` |
| 2 | `invalid_input` |
| 3 | `data_error` |

Ten curated folios that have no atlas link can also be found by name. Existing atlas gaps retain empty botanical panels. The package is a textual lookup. For photo identification, see the [Floralia Library project](https://github.com/stellablack528/Floralia-Library).

See [RIGHTS.md](RIGHTS.md) for source attribution and [LICENSE](LICENSE) for the MIT license.
