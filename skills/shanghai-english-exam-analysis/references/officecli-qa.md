# Compact OfficeCLI QA

OfficeCLI is the final structural inspector, not the paragraph-by-paragraph authoring engine. This keeps prompts and command output small while the bundled renderer guarantees stable styles.

Run:

```bash
officecli validate output.docx
officecli view output.docx issues
officecli view output.docx html -o preview.html
```

Then render the DOCX to page images and inspect every page. `validate` must have no OpenXML error. Treat these `issues` findings as review prompts, not automatic failures:

- missing first-line indent in titles, headings, answer lines, notes or table cells;
- intentional empty spacing paragraphs;
- short answer lines that do not need body-style indentation.

Do not allow clipping, fixed-height table rows, non-repeating headers, broken page numbering, isolated headings, malformed lists or unreadable font substitution. Use OfficeCLI mutation commands only for a targeted repair that the renderer does not support; otherwise update the JSON or renderer and regenerate.


For quick answers, `qa_analysis.py` must verify that the preferred table width, column grid and every header/body cell agree, with no overflow past the section margins. A visually acceptable PDF does not override conflicting DOCX widths. Long answers must wrap within the answer column.
