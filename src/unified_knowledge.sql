CREATE TABLE folio_details (
    class_key TEXT PRIMARY KEY REFERENCES flower_classes(class_key),
    position INTEGER NOT NULL UNIQUE CHECK (position > 0),
    model_class_id INTEGER UNIQUE CHECK (model_class_id >= 0),
    details_json TEXT NOT NULL CHECK (json_valid(details_json))
) STRICT;

ALTER TABLE cultural_entries ADD COLUMN excerpt TEXT;
ALTER TABLE cultural_entries ADD COLUMN excerpt_language TEXT;
ALTER TABLE cultural_entries ADD COLUMN citation_title TEXT;
ALTER TABLE cultural_entries ADD COLUMN citation_publisher TEXT;
ALTER TABLE cultural_entries ADD COLUMN provenance_type TEXT NOT NULL DEFAULT 'editorial_summary'
    CHECK (provenance_type IN ('editorial_summary', 'original_quote'));
ALTER TABLE cultural_entries ADD COLUMN location_verified INTEGER NOT NULL DEFAULT 0 CHECK (location_verified IN (0, 1));
ALTER TABLE cultural_entries ADD COLUMN folio_position INTEGER CHECK (folio_position > 0);
ALTER TABLE cultural_entries ADD COLUMN translation_json TEXT CHECK (json_valid(translation_json));
CREATE UNIQUE INDEX folio_cultural_order ON cultural_entries(class_key, folio_position);

CREATE TABLE document_evidence_next (
    evidence_id INTEGER PRIMARY KEY,
    class_key TEXT NOT NULL REFERENCES flower_classes(class_key),
    parse_id INTEGER NOT NULL,
    page_number INTEGER NOT NULL,
    topic TEXT NOT NULL CHECK (length(trim(topic)) > 0),
    excerpt TEXT NOT NULL CHECK (length(trim(excerpt)) > 0),
    content TEXT NOT NULL CHECK (length(trim(content)) > 0),
    origin TEXT NOT NULL CHECK (origin IN ('source_statement', 'inference')),
    review_status TEXT NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending', 'approved', 'rejected')),
    provenance_type TEXT CHECK (provenance_type IN ('editorial_summary', 'original_quote')),
    FOREIGN KEY (parse_id, page_number)
        REFERENCES document_pages(parse_id, page_number) ON DELETE CASCADE
) STRICT;

INSERT INTO document_evidence_next
SELECT evidence_id, class_key, parse_id, page_number, topic, excerpt, content, origin,
    CASE review_status WHEN 'verified' THEN 'approved' ELSE review_status END,
    CASE origin WHEN 'source_statement' THEN 'original_quote' END
FROM document_evidence;
DROP TABLE document_evidence;
ALTER TABLE document_evidence_next RENAME TO document_evidence;
CREATE INDEX document_evidence_by_class ON document_evidence(class_key, review_status, origin);
CREATE INDEX document_evidence_by_page ON document_evidence(parse_id, page_number);

CREATE TABLE knowledge_migrations (
    name TEXT PRIMARY KEY
) STRICT;
