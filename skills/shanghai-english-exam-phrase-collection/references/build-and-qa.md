# 构建、缓存与 QA

模型完成逐条筛选、来源核对和语义复核后，从 `phrase-content.json` 生成 DOCX；仅将无法判断的条目交用户确认，不要求用户逐条审核后才构建：

```bash
python3 scripts/build_phrase_collection.py --content phrase-content.json \
  --output output/2025虹口词组积累.docx --workdir tmp/phrase-build
```

也兼容位置参数：`build_phrase_collection.py phrase-content.json -o ... --workdir ...`。
使用 `--force` 忽略缓存；使用 `--no-render` 只生成 DOCX 和结构 QA，不调用 OfficeCLI、LibreOffice 或 Poppler。

构建器把 `content`、构建器自身、渲染器、QA 脚本和自动发现账本的 SHA-256（无账本时为 `none`）以及 DOCX、QA 报告哈希写入 `build-state.json`。只有所有哈希一致、当前 `validate_collection()` 仍无 errors，且最近报告的 `errors` 为空时才复用 DOCX；重建后会再次运行结构 QA。内容同目录或工作目录的 `exam-ledger.json` 会自动用于指纹比对。

`qa-report.json` 是统一报告，包含来源 `provenance`（source fingerprint、ledger path 与 ledger SHA-256）、结构 QA（字体、PAGE 域、表格）、`stages`（structure、officecli、pdf、png、contact_sheet）、warnings/errors、每条外部命令的 command/exit_code/status/stdout/stderr、OfficeCLI JSON 解析摘要、preview HTML 路径，以及 PDF 页数、A4 判断、PNG 页面和联系表。OfficeCLI 支持顶层结果和 `{success,data}` envelope；`success:false`、`validate` 的 invalid/errors/OpenXML error、或不可解析 JSON 都是 errors。PAGE query 必须返回至少一个可用 PAGE field；摘要写入 `officecli.query.page_field_count`，并兼容顶层/list 及 `data.items/results/fields` 等容器。`view issues` 会在摘要中写入 `issues`、`error_count` 与 `warning_count`：首行缩进、空段类提示是 warnings，结构性和其他未明确允许的问题是 errors。PDF 命令失败、页数非正或非 A4 会使 pdf/render stage 失败；PNG 缺页或失败也会使 PNG 和联系表阶段失败。结构 QA 的 warnings 不会作为失败。

渲染模式按下列固定顺序调用 OfficeCLI：

```text
officecli close <docx>
officecli validate <docx> --json
officecli query <docx> field[fieldType=page] --json
officecli view <docx> issues --json
officecli view <docx> html -o <preview.html> --json
```

工具优先读取 `PHRASE_COLLECTION_OFFICECLI`、`PHRASE_COLLECTION_SOFFICE`、`PHRASE_COLLECTION_PDFINFO`、`PHRASE_COLLECTION_PDFTOPPM`（也接受对应无前缀变量），随后才用系统 `PATH` 发现。每次渲染都在 `workdir/render-runs/` 下创建唯一 run 目录，杜绝旧 PDF、PNG 和 preview 污染。LibreOffice 使用工作目录内独立 profile（`file:` URI）、Fontconfig 缓存，并显式包含 `/System/Library/Fonts/Supplemental`；不会依赖或写入任何 Codex runtime 路径。
