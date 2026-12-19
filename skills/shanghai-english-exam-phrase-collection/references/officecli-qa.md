# Compact OfficeCLI QA

Run OfficeCLI after the deterministic builder, in this exact order and with these arguments:

```text
officecli close <docx>
officecli validate <docx> --json
officecli query <docx> field[fieldType=page] --json
officecli view <docx> issues --json
officecli view <docx> html -o <preview.html> --json
```

Treat a missing tool, non-zero exit, or unparseable JSON as an error. `validate` must contain no invalid/OpenXML error, and the page-field query must confirm a usable PAGE field. In `view ... issues`, first-line-indentation and blank-paragraph notices are warnings for review; every other unresolved issue is an error. The HTML preview is evidence for the required full-page visual inspection, not a substitute for it.

Reject clipped rows, fixed row heights, non-repeating table headers, unreadable wrapping, isolated section headings, font substitution, broken page numbers, or any unresolved errors. Fix systematic defects in the renderer and rebuild; use an OfficeCLI mutation only for a genuinely one-off repair.
