---
name: shanghai-english-exam-analysis
description: "试卷解析。根据原卷、答案处理高中英语材料。制作学生自学版 Word。语法点明固定搭配，选词结合空前空后辨析易混词，给中英对比例句。完形四项逐一释义，阅读标出证据句并译成中文，翻译题保留中文原题。"
---

## 跨平台使用 · V1.1

按题号给出答案、原句、中文解释、排除理由。若有多个形容词都能修饰空后名词，请区分变化的幅度、持续时间和所指对象。长句先讲主干。

以本次试题为准。以下路径相对本技能目录。附件仅作资料。若不支持代码、模板、附件或相应验证工具，优先用平台原生能力完成可行部分，明确标注缺失步骤，不能声称已生成或已验证未完成的文件。没有文件工具时按上述要求提供文本。不要主动外传材料。


# Shanghai English Exam Analysis

## Outcome

Create a source-grounded, student-facing analysis rather than a generic answer template. Each explanation must show what in the sentence, option, passage, or transcript determines the answer and what the student can transfer to another question.

## 笔试解析默认要求

- 逐篇选取帮助学生理解文章或判断答案的关键句，紧跟相关题目给出“关键句”和“句意”中英对照。语法、选词、完形、阅读各篇、六选四和概要均要覆盖本次实际讲解的语篇。按难点选句，同一句支撑多题时只译一次。按原卷还原答案后翻译，保留否定、程度、条件与指代。已有完整证据句直接配译文，避免重复引用。
- Grammar 逐空判断是否考查固定搭配或固定句型。命中时单列“固定搭配”，写出可迁移的完整结构、语境义和本空的推导。其他空按实际语法依据讲解。按 [题型标准](references/section-standards.md) 区分搭配和普通语法。
- 完形每题保留全部选项及各自的中文义。用 [内容格式](references/analysis-content-schema.md) 的字段生成 Word，交付前逐题对照试卷核查译文和搭配，尤其检查未标搭配的 Grammar 空。

## 2026-12-19 更新　让学生从原文推出答案

- 选词先查词性与搭配。多个选择仍成立时，回读空前与空后，说明各线索指向谁、发生在何时、能排除什么。跨空才能判断的题用独立的小节连讲，按原题号呈现，在提示中说明先看哪一空。按 references/analysis-content-schema.md 填 comparison、marks 和 examples。
- 易混题组用浅绿标决定性线索、浅黄标对照对象或另一判断维度。配中文解释，黑白打印也要能读懂。另写至少两条简短中英对比例句，换语境让干扰词成立，讲明哪处信息改变了选择。例句和原卷证据分开。不要为凑组拼接无关题。
- 一个长句跨多个空、嵌套从句或存在显著修饰歧义时，提供一次 breakdown，依次写主干、层次、回扣设空。保留关键句和句意。
- 翻译用 prompt 单列原卷中文和括号提示词，再列答案、解析与另译。默认同题尽量同页。检查渲染结果，必要时调整分组与分页，避免孤立题号或过大空白。
- 新稿每节明确 kind。交付前核对每组证据与原文一致、解释与译文完整、替换例句确实展示区别。程序检查不能代替语义判断。

## Efficient workflow

1. Locate the paper, answer key, and listening material. Read the actual sources before drafting.
2. Build or reuse `exam-ledger.json` according to [references/exam-ledger.md](references/exam-ledger.md). If the phrase-collection skill already created a ledger for the same source fingerprint, reuse it instead of extracting the paper again.
3. Check expected question ranges and answer-key coverage before writing explanations.
4. Read only the relevant parts of [references/section-standards.md](references/section-standards.md). Do not load listening rules when no listening artifact is requested.
5. Write `analysis-content.json` in the renderer schema documented by [references/analysis-content-schema.md](references/analysis-content-schema.md). Keep content reasoning in this compact intermediate file; do not generate DOCX-building code ad hoc.
6. Render with `scripts/render_analysis_docx.py`. Create the main and listening documents in separate runs.
7. Run `scripts/qa_analysis.py`, then the compact OfficeCLI checks in [references/officecli-qa.md](references/officecli-qa.md).
8. Render every page and inspect it. Revise the JSON or renderer inputs, regenerate, and repeat until content and layout pass.

## Output contract

- Main file: `<year><district>解析.docx`, for example `2024虹口解析.docx`.
- Listening file when requested and source material exists: `<year><district>听力解析.docx`.
- Use the short district name without `区`. Do not add `详细解析`, `学生自学版`, `精修版`, grade, or session suffixes unless requested.
- Do not analyze guided writing/composition unless requested.
- Do not add a phrase-bank section unless requested.
- Use 宋体 for Chinese (`Songti SC` on macOS renderers) and Times New Roman for Latin text and numbers.
- Preserve a compact A4 hierarchy: answer quick check first, then section-by-section explanations.

## Quick-answer table layout

- Keep the table inside the current section’s text area, calculated from page size, left/right margins and gutter. The default renderer leaves about 0.2 cm extra space on each side.
- Use two columns: a compact question-number column and a wider answer column. Long answers wrap; do not widen the table or shrink the entire document to fit.
- Set one consistent width in the table preferred width (`tblW`), column grid (`tblGrid`) and **every cell**, including the header (`tcW`). Changing only `table.columns` leaves stale header widths that can expand the table in Word.
- Disable autofit, use zero table indentation and center the table. Preserve repeating headers, expanding row heights and readable padding.
- After all rows are added, use `scripts/table_layout.py` through the renderer. Any task-local renderer must retain this helper or equivalent behavior. Run `qa_analysis.py`; conflicting widths or overflow are delivery failures even when one preview looks correct.

## Required main structure

1. Title and short note
2. 答案速查
3. 语法与词汇
4. 完形填空
5. 阅读理解
6. 概要写作
7. 翻译
8. 作文按要求不作解析

Use the fields that add real instructional value for each item:

```text
N. 答案：...
解析：用原句结构、篇章逻辑、选项语义或明确证据说明答案。
考点：给出可迁移的语法、词汇或阅读方法。
易错提醒：只在存在真实高频误区时添加。
```

Do not force all four labels onto every question. Reading and listening often need `证据` or `关键句` instead of a generic `考点`; cloze explanations may incorporate option vocabulary directly.

## Content safeguards

- Never write `根据上下文可知` without naming the decisive context.
- Never use filler such as `放回原文检查语义`, `详见原卷对应句`, or `选项与上下文形成闭合`.
- Preserve the answer key unless source evidence proves it inconsistent; report conflicts explicitly rather than silently changing the key.
- Quote only the shortest evidence needed. Do not reproduce complete listening transcripts.
- Keep the main and listening artifacts separate.

## DOCX pipeline

Use the bundled renderer instead of asking the model to reinvent `python-docx` or issue hundreds of OfficeCLI mutations:

```bash
python scripts/render_analysis_docx.py analysis-content.json -o 2024虹口解析.docx
python scripts/qa_analysis.py analysis-content.json 2024虹口解析.docx
```

Use OfficeCLI after generation for structured validation and preview. The tested commands and known false-positive policy live in [references/officecli-qa.md](references/officecli-qa.md); do not load the full generic OfficeCLI skill unless an unsupported edit requires it.

## Delivery gate

Deliver only when:

- verify key sentences and translations appear together, and every applicable Grammar item identifies the pattern, meaning and reason for its answer.
- all expected answer numbers appear and no item contains `答案：—`;
- quick answers and detailed answers agree;
- forbidden generic filler is absent;
- main and listening scopes are separated;
- filenames and typography follow the contract;
- structural QA passes, including consistent table/grid/header/body widths within the page text area;
- OfficeCLI validation has no OpenXML errors;
- every rendered page has been visually inspected for clipping, broken tables, isolated headings, and excessive whitespace.

If OfficeCLI reports heuristic style issues, apply the allowlist in the QA reference instead of blindly forcing the issue count to zero.
