# Exam ledger

`exam-ledger.json` is the shared, source-grounded intermediate representation for the analysis and phrase-collection skills. Create it once per paper and reuse it only when `source_fingerprint` still matches the source files.

## Minimum shape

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
      "questions": [
        {"number": "56", "stem": "...", "options": {"A": "..."}, "official_answer": "B"}
      ]
    }
  ],
  "translation_answers": [{"number": "1", "chinese": "...", "official_english": "..."}]
}
```

## Rules

- Compute the fingerprint from all source bytes, not filenames or modification times.
- Preserve exact source wording in `source_text`, stems, options and official answers. Normalize only in downstream phrase entries.
- Give every section a stable ID. Keep Reading A/B/C, six-choice, summary and translation distinct.
- Record missing answer keys and source conflicts explicitly; never fill them by guesswork.
- Exclude listening transcript text from a main-paper ledger unless a listening artifact is requested. A separate listening ledger is preferred.
- A downstream file may cite the ledger fingerprint. If any source changes, rebuild the ledger and downstream JSON.

