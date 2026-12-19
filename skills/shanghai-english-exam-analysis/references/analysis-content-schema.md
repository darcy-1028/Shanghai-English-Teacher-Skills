# Analysis content schema

The renderer accepts UTF-8 JSON with this shape:

```json
{
  "schema_version": "1.0",
  "document_kind": "main",
  "source_fingerprint": "sha256:...",
  "metadata": {"year": "2024", "district": "虹口", "session": "二模"},
  "title": "2024年虹口区高三英语二模解析",
  "note": "本解析供核对与复习使用。",
  "quick_answers": [{"label": "21-30", "value": "..."}],
  "sections": [
    {
      "heading": "语法与词汇",
      "overview": "可选的本节提示。",
      "items": [
        {
          "number": "21",
          "answer": "which",
          "analysis": "...",
          "evidence": "...",
          "point": "...",
          "trap": "...",
          "vocabulary": ["A. ...：..."]
        }
      ]
    }
  ],
  "closing_note": "作文按要求不作解析。"
}
```

### 关键句与 Grammar 字段

在需要讲解的题目中使用以下字段。每篇独立语篇至少选一处关键句，多处可按顺序追加。每道 Grammar 题显式填写 collocations 数组，无搭配考点填 []，其余题型可省略该字段。旧稿修订时保留既有 key_sentences。仅含翻译、作文或单独听力的任务按原有范围处理。

```json
{
  "key_sentences": [
    {"english": "Imagine using the enormous capacity of shipping to take delivery trucks off the roads.", "chinese": "设想一下，利用水运的巨大运力，让路上的送货卡车少一些。"}
  ],
  "collocations": [
    {"pattern": "imagine doing sth.", "meaning": "设想做某事", "reason": "imagine 后接动名词作宾语，所以 use 要变为 using。"}
  ]
}
```

按语篇分节，建议在 section 标注 kind，取 grammar、vocabulary、cloze、reading、six-choice、summary、translation 之一。合并章节时可在 item 标注 kind 区分题型。自动检查字段和排版，人工核对选句依据、翻译准确性和搭配是否漏判。

Required: `document_kind`, `title`, non-empty `sections`, and for every item `number`, `answer`, `analysis`. Optional fields should be omitted rather than filled with `—` or generic prose. `document_kind` is `main` or `listening`; never mix both scopes in one JSON file.

`quick_answers` is for compact answer ranges. The QA script compares any individual entries encoded as `21:A 22:B` or `21-A, 22-B` with detailed answers. Keep answer keys as strings to preserve values such as `1/2`.


## 增强字段（2026-12-19）

新翻译题须写 kind 为 translation（可由节继承）和题目级 prompt，如 “再急也要听别人把话说完。(spare)”。旧稿若以“中文题干(提示词)＋全角空格＋解析”保存，脚本可自动拆开。其他旧格式从原卷核对后补字段。
长句题在首个相关 item 写 "breakdown": ["主干内容","句法层次","各空推导"]。三个字符串都必须填写。
易混组使用单独 section，保留原题号与原有必填字段。以下展示该节新增字段。

```json
{
  "new_page": true,
  "keep_group": true,
  "comparison": {
    "reason": "下文明确恢复的是销量，绿色提示时长。黄色标出成本的升幅，两者的变化对象不同。",
    "examples": [
      {"english":"Sales fell by 90%, a dramatic decline.","chinese":"销量下跌九成，数字说明幅度大。"},
      {"english":"Prices returned to normal after a temporary rise.","chinese":"价格短暂上涨后恢复原状，后文说明持续时间短。"}
    ]
  }
}
```

在本组各 item 的 key_sentences 数组元素中，除 english 与 chinese 外，按需写 "marks": {"clue":["recovered within days"],"contrast":["costs nearly doubled"]}。每个短语需原样且唯一出现于本句，不得重叠。两类可分布在不同题，整组至少两题并同时包含两类标色。例句也可附 marks。无需辨析时省略 comparison。
new_page 默认 false，仅在需要时节前分页。易混组默认同页，过长可设 keep_group 为 false 并逐题保持完整。单题超过一页可设 item.allow_split 为 true，保持答案与解析相连、关键句与译文相连，复核实际分页。
