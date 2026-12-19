#!/usr/bin/env python3
"""Build, validate, cache, and optionally render a phrase-collection DOCX."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

# The builder is both an executable script and an importable ``build`` API.
# Importing it through importlib does not add this directory to sys.path.
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from qa_phrase_collection import validate_collection
from render_phrase_collection_docx import render as render_docx


TOOL_ENV = {
    "officecli": ("PHRASE_COLLECTION_OFFICECLI", "OFFICECLI"),
    "soffice": ("PHRASE_COLLECTION_SOFFICE", "SOFFICE"),
    "pdfinfo": ("PHRASE_COLLECTION_PDFINFO", "PDFINFO"),
    "pdftoppm": ("PHRASE_COLLECTION_PDFTOPPM", "PDFTOPPM"),
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
        temporary = Path(handle.name)
    temporary.replace(path)


def read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def find_tool(name: str) -> str | None:
    for variable in TOOL_ENV[name]:
        if os.environ.get(variable):
            return os.environ[variable]
    return shutil.which(name)


def command_record(command: list[str], environment: dict[str, str] | None = None) -> dict[str, Any]:
    try:
        completed = subprocess.run(command, capture_output=True, text=True, env=environment, check=False)
    except OSError as exc:
        return {"command": command, "exit_code": None, "status": "failed", "stdout": "", "stderr": str(exc)}
    return {
        "command": command,
        "exit_code": completed.returncode,
        "status": "ok" if completed.returncode == 0 else "failed",
        "stdout": completed.stdout or "",
        "stderr": completed.stderr or "",
    }


def run_required(
    tool_name: str,
    command: list[str],
    commands: list[dict[str, Any]],
    errors: list[dict[str, str]],
    environment: dict[str, str] | None = None,
) -> dict[str, Any]:
    if not command[0]:
        record = {"command": command, "exit_code": None, "status": "missing", "stdout": "", "stderr": f"missing {tool_name}"}
    else:
        record = command_record(command, environment)
    commands.append(record)
    if record["status"] != "ok":
        errors.append({"code": f"{tool_name}_failed", "message": f"{tool_name} command failed: {' '.join(str(part) for part in command)}"})
    return record


def font_environment(workdir: Path) -> tuple[dict[str, str], Path]:
    workdir = Path(workdir).expanduser().resolve()
    font_root = (workdir / "fontconfig").resolve()
    cache = (font_root / "cache").resolve()
    profile = (workdir / "libreoffice-profile").resolve()
    cache.mkdir(parents=True, exist_ok=True)
    profile.mkdir(parents=True, exist_ok=True)
    config = font_root / "fonts.conf"
    config.write_text(
        "<?xml version=\"1.0\"?>\n<!DOCTYPE fontconfig SYSTEM \"fonts.dtd\">\n"
        "<fontconfig><dir>/System/Library/Fonts</dir><dir>/System/Library/Fonts/Supplemental</dir>"
        f"<cachedir>{xml_escape(str(cache))}</cachedir></fontconfig>\n",
        encoding="utf-8",
    )
    environment = os.environ.copy()
    environment.update({"FONTCONFIG_FILE": str(config), "FONTCONFIG_PATH": str(font_root), "XDG_CACHE_HOME": str(cache)})
    return environment, profile


def natural_page_key(path: Path) -> tuple[int, str]:
    match = re.search(r"(\d+)(?=\.png$)", path.name)
    return (int(match.group(1)) if match else sys.maxsize, path.name)


def write_contact_sheet(pages: list[Path], destination: Path) -> None:
    images = "\n".join(f'<li><img src="{page.name}" alt="{page.name}"></li>' for page in pages)
    destination.write_text(f"<!doctype html><meta charset=\"utf-8\"><ol>{images}</ol>\n", encoding="utf-8")


def discover_ledger(content: Path, workdir: Path) -> Path | None:
    for candidate in (content.parent / "exam-ledger.json", workdir / "exam-ledger.json"):
        if candidate.is_file():
            return candidate
    return None


def reusable(
    state: dict[str, Any] | None,
    report: dict[str, Any] | None,
    report_path: Path,
    output: Path,
    hashes: dict[str, str],
    current_structure: dict[str, Any] | None,
) -> bool:
    if not state or not report or not output.is_file() or report.get("errors") or not current_structure or current_structure.get("errors"):
        return False
    if any(state.get(f"{key}_sha256") != value for key, value in hashes.items()):
        return False
    if state.get("output_sha256") != sha256_file(output):
        return False
    report_hash = state.get("qa_report_sha256")
    return isinstance(report_hash, str) and report_hash == sha256_file(report_path)


def office_issue_text(issue: Any) -> str:
    if isinstance(issue, dict):
        return " ".join(str(value) for value in issue.values()).casefold()
    return str(issue).casefold()


def is_office_warning(issue: Any) -> bool:
    text = office_issue_text(issue)
    return any(marker in text for marker in ("first-line indent", "first line indent", "first-line indentation", "blank paragraph", "empty paragraph", "首行缩进", "空段"))


def is_openxml_failure(issue: Any) -> bool:
    text = office_issue_text(issue)
    return "openxml" in text and ("error" in text or "corrupt" in text)


def parse_office_json(
    record: dict[str, Any], kind: str, errors: list[dict[str, str]], warnings: list[dict[str, str]]
) -> dict[str, Any]:
    """Turn OfficeCLI's JSON contract into a stable summary and semantic errors."""
    summary: dict[str, Any] = {"ok": record["status"] == "ok", "parsed": False, "issues": [], "error_count": 0, "warning_count": 0}
    if record["status"] != "ok":
        return summary
    try:
        value = json.loads(record["stdout"])
    except json.JSONDecodeError:
        errors.append({"code": f"officecli_{kind}_unparseable", "message": f"OfficeCLI {kind} output is not valid JSON"})
        return summary
    summary["parsed"] = True
    issues: list[Any] = []
    invalid = False
    success: bool | None = None
    data: Any = value
    if isinstance(value, list):
        issues = value
    elif isinstance(value, dict):
        success = value.get("success") if isinstance(value.get("success"), bool) else None
        data = value.get("data", value)
        sources = (value, data) if isinstance(data, dict) else (value,)
        for source in sources:
            for field in ("errors", "issues", "problems"):
                candidate = source.get(field)
                if isinstance(candidate, list) and candidate:
                    issues.extend(candidate)
                elif candidate:
                    issues.append(candidate)
            invalid = invalid or source.get("valid") is False or source.get("isValid") is False
        if success is False:
            invalid = True
            issues.append(value.get("error") or value.get("message") or "OfficeCLI reported success=false")
        if isinstance(data, str) and is_openxml_failure(data):
            invalid = True
            issues.append(data)
        if kind == "validation" and any(is_openxml_failure(issue) for issue in issues):
            invalid = True
        if kind == "document" and isinstance(data, dict) and isinstance(data.get("count"), int) and data["count"] > len(issues):
            issues.extend(["OfficeCLI reported undisclosed document issue"] * (data["count"] - len(issues)))
    else:
        invalid = True
    error_issues, warning_issues = [], []
    if kind == "document":
        for issue in issues:
            (warning_issues if is_office_warning(issue) else error_issues).append(issue)
    else:
        error_issues = issues
    summary.update({"ok": not invalid and not error_issues, "issues": issues, "value": value, "data": data, "success": success, "error_count": len(error_issues) + int(invalid and not error_issues), "warning_count": len(warning_issues)})
    if warning_issues:
        warnings.append({"code": "officecli_document_warning", "message": f"OfficeCLI document reported {len(warning_issues)} review prompt(s)"})
    if invalid or error_issues:
        suffix = "validation_issue" if kind == "validation" else "document_issue" if kind == "document" else "page_field_issue"
        errors.append({"code": f"officecli_{suffix}", "message": f"OfficeCLI {kind} reported invalid data or issues"})
    return summary


def is_page_field(value: Any) -> bool:
    if isinstance(value, str):
        return bool(re.search(r"\bpage\b", value, re.IGNORECASE))
    if not isinstance(value, dict):
        return False
    direct_values = [value.get(key) for key in ("fieldType", "field_type", "instruction", "type")]
    if any(isinstance(item, str) and re.search(r"\bpage\b", item, re.IGNORECASE) for item in direct_values):
        return True
    return is_page_field(value.get("format"))


def page_field_records(value: Any) -> list[Any]:
    if isinstance(value, list):
        return [item for item in value if is_page_field(item)]
    if isinstance(value, dict):
        records = [value] if is_page_field(value) else []
        for key in ("results", "items", "fields"):
            records.extend(page_field_records(value.get(key)))
        return records
    return [value] if is_page_field(value) else []


def parse_page_field_query(record: dict[str, Any], errors: list[dict[str, str]]) -> dict[str, Any]:
    summary: dict[str, Any] = {"ok": False, "parsed": False, "page_field_count": 0, "fields": []}
    if record["status"] != "ok":
        errors.append({"code": "officecli_page_field_issue", "message": "OfficeCLI PAGE field query command failed"})
        return summary
    try:
        value = json.loads(record["stdout"])
    except json.JSONDecodeError:
        errors.append({"code": "officecli_page_field_unparseable", "message": "OfficeCLI PAGE field query output is not valid JSON"})
        return summary
    summary["parsed"] = True
    success = value.get("success") if isinstance(value, dict) and isinstance(value.get("success"), bool) else None
    data = value.get("data", value) if isinstance(value, dict) else value
    fields = page_field_records(data)
    count = len(fields)
    summary.update({"success": success, "data": data, "value": value, "fields": fields, "page_field_count": count, "ok": success is not False and count > 0})
    if not summary["ok"]:
        errors.append({"code": "officecli_page_field_issue", "message": "OfficeCLI query did not return a usable PAGE field"})
    return summary


def build(content: Path, output: Path, workdir: Path, force: bool, render: bool) -> dict[str, Any]:
    """Build *output*, preserving it only when source, scripts, report and bytes match."""
    content = Path(content).expanduser().resolve(strict=True)
    output = Path(output).expanduser().resolve()
    workdir = Path(workdir).expanduser().resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    script_dir = Path(__file__).resolve().parent
    content_data = json.loads(content.read_text(encoding="utf-8"))
    ledger = discover_ledger(content, workdir)
    hashes = {
        "content": sha256_file(content),
        "builder": sha256_file(Path(__file__).resolve()),
        "renderer": sha256_file(script_dir / "render_phrase_collection_docx.py"),
        "qa": sha256_file(script_dir / "qa_phrase_collection.py"),
        "ledger": sha256_file(ledger) if ledger else "none",
    }
    report_path, state_path = workdir / "qa-report.json", workdir / "build-state.json"
    old_report, state = read_json(report_path), read_json(state_path)
    current_structure = validate_collection(content, output, ledger) if output.is_file() else None
    reuse = not force and reusable(state, old_report, report_path, output, hashes, current_structure)
    if reuse:
        docx_status = "reused"
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        render_docx(content_data, output)
        docx_status = "built"

    structure = validate_collection(content, output, ledger)
    errors: list[dict[str, str]] = list(structure["errors"])
    warnings: list[dict[str, str]] = list(structure["warnings"])
    commands: list[dict[str, Any]] = []
    render_report: dict[str, Any] = {"status": "skipped", "page_count": None, "a4": None, "pdf": None, "pages": []}
    stages: dict[str, dict[str, Any]] = {"structure": {"status": "ok" if not structure["errors"] else "failed"}}
    office_summary: dict[str, Any] = {}
    preview_html: str | None = None

    if render:
        runs_root = workdir / "render-runs"
        runs_root.mkdir(parents=True, exist_ok=True)
        render_dir = Path(tempfile.mkdtemp(prefix="render-", dir=runs_root))
        environment, profile = font_environment(workdir)
        officecli = find_tool("officecli")
        preview = render_dir / "officecli-preview.html"
        preview_html = str(preview)
        # The five OfficeCLI calls are deliberately always issued in this exact order.
        office_records = []
        for command in (
            [officecli, "close", str(output)],
            [officecli, "validate", str(output), "--json"],
            [officecli, "query", str(output), "field[fieldType=page]", "--json"],
            [officecli, "view", str(output), "issues", "--json"],
            [officecli, "view", str(output), "html", "-o", str(preview), "--json"],
        ):
            office_records.append(run_required("officecli", command, commands, errors, environment))
        office_summary = {
            "validation": parse_office_json(office_records[1], "validation", errors, warnings),
            "query": parse_page_field_query(office_records[2], errors),
            "document": parse_office_json(office_records[3], "document", errors, warnings),
        }
        stages["officecli"] = {"status": "ok" if all(value["ok"] for value in office_summary.values()) and all(record["status"] == "ok" for record in office_records) else "failed"}

        soffice = find_tool("soffice")
        convert = [soffice, "--headless", f"-env:UserInstallation={profile.resolve().as_uri()}", "--convert-to", "pdf", "--outdir", str(render_dir), str(output)]
        soffice_record = run_required("soffice", convert, commands, errors, environment)
        pdf = render_dir / f"{output.stem}.pdf"
        render_report.update({"pdf": str(pdf), "run_dir": str(render_dir), "fontconfig": str(workdir / "fontconfig"), "profile": str(profile), "profile_uri": profile.resolve().as_uri()})
        if soffice_record["status"] != "ok" or not pdf.is_file():
            stages["pdf"] = {"status": "failed"}
            errors.append({"code": "pdf_missing", "message": "LibreOffice did not produce a PDF"})
        else:
            pdfinfo = find_tool("pdfinfo")
            info = run_required("pdfinfo", [pdfinfo, str(pdf)], commands, errors, environment)
            pages_match = re.search(r"^Pages:\s*(\d+)", info["stdout"], re.MULTILINE)
            page_count = int(pages_match.group(1)) if pages_match else 0
            a4 = bool(re.search(r"Page size:.*\bA4\b", info["stdout"], re.IGNORECASE))
            render_report.update({"page_count": page_count, "a4": a4})
            if page_count < 1:
                errors.append({"code": "pdf_page_count_invalid", "message": "pdfinfo did not report a positive page count"})
            if not a4:
                errors.append({"code": "pdf_not_a4", "message": "pdfinfo did not report A4 page size"})
            pdf_ok = info["status"] == "ok" and page_count > 0 and a4
            stages["pdf"] = {"status": "ok" if pdf_ok else "failed"}
            if pdf_ok:
                pdftoppm = find_tool("pdftoppm")
                prefix = render_dir / "page"
                png_record = run_required("pdftoppm", [pdftoppm, "-png", str(pdf), str(prefix)], commands, errors, environment)
                pages = sorted(render_dir.glob("page-*.png"), key=natural_page_key)
                render_report["pages"] = [path.name for path in pages]
                png_ok = png_record["status"] == "ok" and len(pages) == page_count
                if not png_ok:
                    errors.append({"code": "png_page_count_mismatch", "message": f"expected {page_count} PNG pages, found {len(pages)}"})
                stages["png"] = {"status": "ok" if png_ok else "failed"}
                if png_ok:
                    write_contact_sheet(pages, render_dir / "contact-sheet.html")
                    stages["contact_sheet"] = {"status": "ok"}
                else:
                    stages["contact_sheet"] = {"status": "failed"}
        if "png" not in stages:
            stages["png"] = {"status": "skipped"}
        if "contact_sheet" not in stages:
            stages["contact_sheet"] = {"status": "skipped"}
        render_report["status"] = "failed" if any(stage["status"] == "failed" for name, stage in stages.items() if name != "structure") else "rendered"
    else:
        stages.update({"officecli": {"status": "skipped"}, "pdf": {"status": "skipped"}, "png": {"status": "skipped"}, "contact_sheet": {"status": "skipped"}})

    error_codes = {item["code"] for item in errors}
    checks = {
        "fonts": "mixed_font_contract" not in error_codes,
        "page_field": "incomplete_page_field" not in error_codes,
        "tables": not {"docx_table_count_mismatch", "non_repeating_table_header", "fixed_table_row_height"}.intersection(error_codes),
    }
    report: dict[str, Any] = {
        "docx": str(output),
        "docx_status": docx_status,
        "hashes": hashes,
        "provenance": {
            "source_fingerprint": content_data.get("source_fingerprint"),
            "ledger_path": str(ledger) if ledger else None,
            "ledger_sha256": hashes["ledger"],
        },
        "structure": structure,
        "stages": stages,
        "officecli": office_summary,
        "preview_html": preview_html,
        "checks": checks,
        "render": render_report,
        "commands": commands,
        "errors": errors,
        "warnings": warnings,
    }
    atomic_json(report_path, report)
    state_value = {
        **{f"{key}_sha256": value for key, value in hashes.items()},
        "output_sha256": sha256_file(output),
        "qa_report_sha256": sha256_file(report_path),
        "qa_ok": not errors,
        "rendered": render,
    }
    atomic_json(state_path, state_value)
    return {"docx_status": docx_status, "output": str(output), "qa_report": str(report_path), "errors": errors, "warnings": warnings}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("content", nargs="?", type=Path, help="phrase-content JSON (or use --content)")
    parser.add_argument("--content", dest="content_option", type=Path, help="phrase-content JSON")
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--no-render", dest="render", action="store_false", default=True)
    args = parser.parse_args()
    content = args.content_option or args.content
    if content is None or (args.content_option is not None and args.content is not None):
        parser.error("provide exactly one content argument, either positional or --content")
    result = build(content, args.output, args.workdir, args.force, args.render)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(1 if result["errors"] else 0)


if __name__ == "__main__":
    main()
