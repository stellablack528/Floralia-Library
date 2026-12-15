BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS taxon_profiles (
    species_id TEXT PRIMARY KEY,
    taxon_id INTEGER NOT NULL UNIQUE,
    latin_name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    zh_name TEXT NOT NULL,
    en_name TEXT NOT NULL,
    family TEXT NOT NULL,
    genus TEXT NOT NULL,
    source TEXT NOT NULL,
    aliases_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(aliases_json)),
    botany_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (botany_status IN ('pending', 'missing', 'partial', 'collected')),
    botany_checked_at TEXT
) STRICT;
CREATE TABLE IF NOT EXISTS taxon_traits (
    species_id TEXT NOT NULL REFERENCES taxon_profiles(species_id) ON DELETE CASCADE,
    section TEXT NOT NULL CHECK (section IN ('biological_traits', 'morphology')),
    field TEXT NOT NULL,
    zh TEXT NOT NULL CHECK (length(trim(zh)) > 0),
    en TEXT NOT NULL CHECK (length(trim(en)) > 0),
    source_url TEXT NOT NULL,
    source_title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'automatic' CHECK (status IN ('automatic', 'reviewed')),
    PRIMARY KEY (species_id, section, field)
) STRICT;
CREATE TABLE IF NOT EXISTS taxon_literary_records (
    species_id TEXT NOT NULL REFERENCES taxon_profiles(species_id) ON DELETE CASCADE,
    work_url TEXT NOT NULL,
    work_title TEXT NOT NULL,
    author TEXT NOT NULL,
    locator TEXT NOT NULL,
    excerpt TEXT NOT NULL,
    language TEXT NOT NULL,
    matched_term TEXT NOT NULL,
    review_status TEXT NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending', 'approved', 'rejected')),
    PRIMARY KEY (species_id, work_url, locator)
) STRICT;
PRAGMA user_version = 5;
COMMIT;
