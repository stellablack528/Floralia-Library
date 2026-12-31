---
name: floralia-botany
description: Look up published Floralia plant names, scientific taxonomy, botanical profiles, and Chinese or Western cultural folios offline. Use for Chinese, English, or Latin names, family/genus searches, and cited cultural notes. Route plant identification from a photo to the main Floralia project.
---

# Floralia botany

From this skill directory, run the bundled Python 3.10+ CLI. Resolve the script from the skill directory if the current directory differs.

```sh
python scripts/query.py "梅花" --lang zh --json
python scripts/query.py "Magnolia" --field genus --match exact --lang en --limit 8 --json
python scripts/query.py "Prunus persca" --field latin --lang both --limit 5 --json
```

Start with `--json`. A success provides `total` and ranked `results`. Each result gives its ID, matching field and quality, scientific name, family, genus, localized names, and `botany_status`. Botanical traits and morphology include source references where available. A linked `folio` contains regional cultural summaries, citations, and flower language. `related_folios` are family or genus context about named plants. Keep that distinction when answering about a different species.

Explain ambiguity using the returned names and scientific names. Preserve citations and describe gaps using `botany_status`. Cultural records are tagged `chinese` or `western`.

Exit codes `0`, `1`, `2`, and `3` mean success, no match, invalid input, and unavailable or invalid bundled data. With `--json`, unsuccessful queries return `error.code` and `error.message` on stdout. The CLI uses its bundled references and Python's standard library.

For full image recognition, send the user to the [Floralia Library main repository](https://github.com/stellablack528/Floralia-Library) and its local identification setup. For package usage and attribution, see [README.md](README.md) and [RIGHTS.md](RIGHTS.md).
