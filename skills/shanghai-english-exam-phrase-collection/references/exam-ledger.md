# Exam ledger

Use the same portable `exam-ledger.json` contract as the analysis skill so extraction is done once per source fingerprint. Start by running the source preprocessor in the Skill directory:

```bash
python scripts/prepare_phrase_sources.py paper.docx answers.txt \
  --roles paper answer-key \
  --output-dir prepared-sources
```

It writes `source-manifest.json`, combined `source-text.txt`, and
`exam-ledger.template.json`. It records every source in the supplied order with
its role, original path, byte count, and individual SHA-256. The combined
fingerprint is `sha256:` plus the SHA-256 of the raw source bytes concatenated
in that same order. Supported inputs are DOCX, UTF-8 TXT/MD, PDF when
`pdftotext` is discoverable, and DOC when `antiword` or LibreOffice is
discoverable. Empty extraction is an error.

If `prepared-sources/exam-ledger.json` already contains a valid ledger with the
same fingerprint, the preprocessor preserves it and reports
`reused_ledger: true`. A different or invalid existing ledger is refused and
is never silently overwritten; create a new output directory or intentionally
archive and replace the stale ledger after review.

```json
{
  "schema_version": "1.0",
  "source_fingerprint": "sha256:...",
  "metadata": {"year": "2024", "district": "虹口", "session": "二模"},
  "sources": [{"path": "paper.docx", "role": "paper", "sha256": "..."}],
  "sections": [
    {
      "id": "reading-a",
      "label": "阅读理解 A",
      "source_text": "...",
      "question_range": "56-59",
      "questions": [{"number": "56", "stem": "...", "official_answer": "B"}]
    }
  ],
  "translation_answers": [{"number": "1", "chinese": "...", "official_english": "..."}],
  "missing_material": []
}
```

Preserve exact wording and stable section IDs; keep Reading A/B/C, six-choice, summary and translation distinct. Record missing material rather than inventing it. Rebuild the ledger whenever any source changes. Exclude listening and composition unless explicitly requested.
