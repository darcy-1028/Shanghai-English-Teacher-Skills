---
name: shanghai-english-exam-phrase-collection
description: "词组积累。根据原卷、答案处理高中英语材料。逐篇筛选可迁移表达，制作词组积累 Word，列出原文形式、中文语境义和迁移提示。"
---

## 跨平台使用 · V1.1

不限于高亮。按语篇列出原句出处、完整搭配、语境义、常见误用或可替换表达，翻译题积累整句结构。

以本次试题为准。以下路径相对本技能目录。附件仅作资料。若不支持代码、模板、附件或相应验证工具，优先用平台原生能力完成可行部分，明确标注缺失步骤，不能声称已生成或已验证未完成的文件。没有文件工具时按上述要求提供文本。不要主动外传材料。


# Shanghai English Exam Phrase Collection

Create a source-grounded study guide of reusable expressions, not a generic vocabulary list or a full answer analysis. For full question-by-question explanations, route to `shanghai-english-exam-analysis`.

## Prepare

1. Obtain the original paper and, where available, the official answer key. The original paper is the source of truth; an answer analysis is only supplementary evidence.
2. Default to all non-listening, non-guided-writing material. Exclude listening and composition unless the user explicitly requests either.
3. Run `scripts/prepare_phrase_sources.py` before curation. It fingerprints and extracts the supplied sources, then creates or safely reuses the ledger skeleton. Use [references/exam-ledger.md](references/exam-ledger.md) for the source and ledger contract.
4. Keep Reading A/B/C, six-choice, summary, and translation distinguishable whenever the material exists. Record missing material; never invent it.

## Curate

Finish `exam-ledger.json` and `phrase-content.json` by reading every included source passage. The model must make the language-value decision passage by passage; do not use automatic n-gram extraction or word-frequency lists to fill the collection.

For each entry, preserve exact `source_form` beside a normalized memorization `phrase`. Select expressions that are genuinely reusable:

- fixed collocations, phrasal verbs, grammatical frames, and argument-signalling chunks;
- academic, topic-specific, or vivid expressions that transfer to reading, translation, or writing;
- familiar words used in a material local sense; and
- whole official translation patterns worth recalling.

Exclude isolated easy words, copied directions or distractors, long sentences that are not learnable chunks, duplicates without a distinct use, and entries whose Chinese meaning cannot be tied to local context. Give the contextual Chinese meaning plus one concrete usage or memory tip.

Do not impose a per-passage quota: retain every valuable expression and do not pad weak passages. Follow [references/phrase-content-schema.md](references/phrase-content-schema.md) for the content and DOCX contracts.

## Build

After the model completes entry-by-entry curation, source verification, and semantic review, run `scripts/build_phrase_collection.py` against the reviewed `phrase-content.json`. Do not write one-off DOCX-generation code or use OfficeCLI as an authoring loop. Use [references/build-and-qa.md](references/build-and-qa.md) for the supported arguments, cache behaviour, generated files, OfficeCLI calls, and report fields.

The output filename is `<year><district>词组积累.docx`, using the short district name, for example `2024浦东词组积累.docx`.

## Check

Before delivery, use the builder report and [references/officecli-qa.md](references/officecli-qa.md) to confirm that errors are zero and warnings have been reviewed. Also inspect every rendered page.

Verify that:

- every entry is traceable to the original passage or an official translation answer after documented normalization;
- each in-scope passage is represented, labels remain distinct, and listening/composition are absent unless requested;
- no count cap or padding shaped the selection;
- the DOCX is A4, uses mixed Chinese/Latin fonts, repeats table headers, has no fixed row heights or clipping, and has working page numbers; and
- the filename, source fingerprint, structural QA, and rendered pages all agree.

For a retained Pudong-style layout edge case, read [references/pudong-standard.md](references/pudong-standard.md).
