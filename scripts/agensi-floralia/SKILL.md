---
name: floralia-botany
description: Look up Floralia plant names, scientific taxonomy, and cited Chinese or Western cultural notes offline. Use for Chinese, English, and Latin name searches or family and genus lookups.
license: MIT
compatibility: Python 3.10 or newer in an agent session that can run a Python script. Uses the standard library and runs offline.
---

# Floralia Botany Lookup

Run the bundled `scripts/query.py` as delivered. The script contains all the reference data it needs and can run by itself from the temporary directory provided by the agent. Pass the user's query as a single argument.

```sh
python query.py "梅花" --lang zh --limit 3 --json
python query.py "Magnolia" --field genus --match exact --lang en --json
python query.py "Prunus persca" --field latin --lang both --json
```

Read the JSON `results` in order. Return relevant names, scientific names, family, genus, and botanical facts. Use the match kind to explain ambiguity. Folios provide sourced cultural summaries in Chinese or Western scope. Related folios refer to the named relatives, while a `missing` botanical status identifies an unpublished profile.

Exit codes `0`, `1`, `2`, and `3` indicate success, no match, invalid input, and invalid data. A failed JSON query returns `error.code` and `error.message`. The 1,000-species atlas and 42 curated folios form a fixed snapshot. This skill handles text lookups only. It does not identify photographs.
