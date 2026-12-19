# Phrase content schema

The renderer accepts UTF-8 JSON:

```json
{
  "schema_version": "2.0",
  "source_fingerprint": "sha256:...",
  "metadata": {"year": "2024", "district": "虹口", "session": "二模"},
  "title": "2024年虹口区高三英语二模",
  "subtitle": "词组积累与记忆安排",
  "usage_note": "本材料按语篇筛选可迁移表达，不设固定条数。",
  "sections": [
    {
      "id": "reading-a",
      "label": "一、阅读理解 A",
      "title": "Drawing Ethical Boundaries",
      "analysis": "语篇讨论科技规则与边界。",
      "source_text": "... draw the line at ...",
      "include_out_of_scope": false,
      "phrases": [
        {
          "phrase": "draw the line at ...",
          "source_form": "draw the line at",
          "meaning": "在……处划定界限",
          "tip": "常用于规则、伦理和权利边界话题。"
        }
      ]
    }
  ]
}
```

## Required content and provenance

- `metadata.year`, `metadata.district` and `metadata.session` identify the paper. The rendered filename must be `<year><district>词组积累.docx`, for example `2025虹口词组积累.docx`.
- `source_fingerprint` is required and uses exactly `sha256:<64 hexadecimal characters>`. When an `exam-ledger.json` is supplied to QA, its `source_fingerprint` must be identical.
- `sections` is a non-empty list. New v2 content must give every section a stable, non-empty `id`; old v1 content without an `id` remains readable but produces a `missing_section_id` warning.
- Required phrase fields are `phrase`, `source_form`, `meaning` and `tip`. `source_form` must be copied exactly from the section's `source_text` or `official_answer_text`; it is the audit anchor even when `phrase` is normalized. Do not add `source_verified: true` as a substitute for evidence.

## Scope and selection rules

- `phrase` and `source_form` must both be unique across the collection after NFKC normalization, case folding and whitespace collapsing.
- A section whose `id` or `label` includes `listening`, `听力`, `guided-writing` or `作文` is outside the normal collection scope. It must set `include_out_of_scope: true` explicitly or QA returns `out_of_scope_section`.
- Do not pad sections to a quota. QA only warns (`suspicious_uniform_counts`) when four or more non-empty sections have the same count, or at least 80% of their counts fall in a range no wider than one.

## Rendered DOCX contract

Each supplied content section—including the standard nine-section collection when all source material is available—must render as a `Heading 1` followed by one four-column table. The document must use A4, repeat every table header, avoid fixed row heights, declare STSong for Chinese runs and Times New Roman for Latin runs, and include a complete `PAGE` field.

Every exact `source_form` must also be visible in the DOCX. When it differs from `phrase`, render it as an `原文：...` support line inside the existing second-column cell; do not add a fifth column. When `source_form` equals `phrase`, the visible phrase line already satisfies this contract.
