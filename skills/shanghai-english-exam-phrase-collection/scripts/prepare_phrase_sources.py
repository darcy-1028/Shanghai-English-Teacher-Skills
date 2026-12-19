#!/usr/bin/env python3
"""Prepare source-fingerprinted text and an exam-ledger template for curation."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from docx import Document


LEDGER_REQUIRED_FIELDS = {
    "schema_version",
    "source_fingerprint",
    "sources",
    "metadata",
    "sections",
    "translation_answers",
    "missing_material",
}


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def extract_docx_text(path: Path) -> str:
    document = Document(path)
    parts = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            parts.extend(cell.text for cell in row.cells)
    return "\n".join(part for part in parts if part)


def run_text_command(command: list[str], description: str) -> str:
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip() or f"exit code {completed.returncode}"
        raise ValueError(f"{description} failed: {detail}")
    return completed.stdout


def extract_doc_text(path: Path) -> str:
    antiword = shutil.which("antiword")
    antiword_error: str | None = None
    if antiword:
        try:
            extracted = run_text_command([antiword, str(path)], "antiword DOC extraction")
            if extracted.strip():
                return extracted
            antiword_error = "antiword DOC extraction produced empty text"
        except ValueError as exc:
            antiword_error = str(exc)

    soffice = shutil.which("soffice")
    if not soffice:
        tools = "antiword or soffice"
        if antiword_error:
            raise ValueError(f"DOC extraction failed with antiword and no {tools} converter is available: {antiword_error}")
        raise ValueError(f"DOC extraction requires {tools} on PATH")
    with tempfile.TemporaryDirectory(prefix="phrase-doc-") as temp:
        tempdir = Path(temp)
        completed = subprocess.run(
            [soffice, "--headless", "--convert-to", "docx", "--outdir", str(tempdir), str(path)],
            capture_output=True,
            text=True,
        )
        converted = next(tempdir.glob("*.docx"), None)
        if completed.returncode != 0 or converted is None:
            detail = completed.stderr.strip() or completed.stdout.strip() or f"exit code {completed.returncode}"
            prefix = f"; antiword also failed: {antiword_error}" if antiword_error else ""
            raise ValueError(f"LibreOffice DOC conversion failed: {detail}{prefix}")
        extracted = extract_docx_text(converted)
        if not extracted.strip():
            prefix = f"; antiword also failed: {antiword_error}" if antiword_error else ""
            raise ValueError(f"LibreOffice DOC conversion produced empty text{prefix}")
        return extracted


def extract_text(path: Path) -> str:
    suffix = path.suffix.casefold()
    if suffix in {".txt", ".md"}:
        return path.read_text(encoding="utf-8")
    if suffix == ".docx":
        return extract_docx_text(path)
    if suffix == ".pdf":
        pdftotext = shutil.which("pdftotext")
        if not pdftotext:
            raise ValueError("PDF extraction requires pdftotext on PATH")
        return run_text_command([pdftotext, str(path), "-"], "pdftotext PDF extraction")
    if suffix == ".doc":
        return extract_doc_text(path)
    raise ValueError(f"unsupported source format: {path.suffix or '<no extension>'}")


def ledger_is_valid(value: Any) -> bool:
    if not isinstance(value, dict) or not LEDGER_REQUIRED_FIELDS.issubset(value):
        return False
    if value["schema_version"] != "1.0":
        return False
    if not isinstance(value["source_fingerprint"], str) or not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", value["source_fingerprint"]):
        return False
    sources = value["sources"]
    if not isinstance(sources, list) or not sources:
        return False
    for source in sources:
        if not isinstance(source, dict):
            return False
        if type(source.get("order")) is not int or source["order"] <= 0:
            return False
        if not isinstance(source.get("role"), str) or not source["role"].strip():
            return False
        if not isinstance(source.get("path"), str) or not source["path"].strip():
            return False
        if type(source.get("bytes")) is not int or source["bytes"] < 0:
            return False
        if not isinstance(source.get("sha256"), str) or not re.fullmatch(r"[0-9a-fA-F]{64}", source["sha256"]):
            return False
    if not isinstance(value["metadata"], dict):
        return False
    for field in ("sections", "translation_answers", "missing_material"):
        items = value[field]
        if not isinstance(items, list) or not all(isinstance(item, (dict, str)) for item in items):
            return False
    return True


def read_existing_ledger(path: Path, fingerprint: str) -> bool:
    if not path.exists():
        return False
    try:
        ledger = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"existing exam-ledger.json is invalid and will not be overwritten: {exc}") from exc
    if not ledger_is_valid(ledger):
        raise ValueError("existing exam-ledger.json is invalid and will not be overwritten")
    if ledger["source_fingerprint"] != fingerprint:
        raise ValueError("existing exam-ledger.json has a different source_fingerprint; refusing to reuse or overwrite it")
    return True


def prepare_sources(paths: list[Path], output_dir: Path, roles: list[str] | None = None) -> dict[str, Any]:
    """Extract sources, write portable provenance artifacts, and preserve a matching ledger."""
    if not paths:
        raise ValueError("at least one source path is required")
    source_paths = [Path(path) for path in paths]
    if roles is not None and len(roles) != len(source_paths):
        raise ValueError("roles length must match the number of source paths")
    if roles is not None and any(not isinstance(role, str) or not role.strip() for role in roles):
        raise ValueError("roles must be non-empty strings")

    resolved_paths: set[Path] = set()
    raw_sources: list[tuple[Path, bytes, str]] = []
    for path in source_paths:
        if not path.exists():
            raise FileNotFoundError(f"source path does not exist: {path}")
        if not path.is_file():
            raise ValueError(f"source path is not a file: {path}")
        resolved = path.resolve()
        if resolved in resolved_paths:
            raise ValueError(f"duplicate source path: {path}")
        resolved_paths.add(resolved)
        raw_bytes = path.read_bytes()
        text = extract_text(path)
        if not text.strip():
            raise ValueError(f"extracted text is empty: {path}")
        raw_sources.append((path, raw_bytes, text.strip()))

    fingerprint = "sha256:" + sha256_bytes(b"".join(raw for _, raw, _ in raw_sources))
    sources = [
        {
            "order": index,
            "role": roles[index - 1] if roles is not None else ("source" if len(raw_sources) == 1 else f"source-{index}"),
            "path": str(path),
            "bytes": len(raw_bytes),
            "sha256": sha256_bytes(raw_bytes),
        }
        for index, (path, raw_bytes, _) in enumerate(raw_sources, 1)
    ]

    output_dir = Path(output_dir)
    reused_ledger = read_existing_ledger(output_dir / "exam-ledger.json", fingerprint)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"schema_version": "1.0", "source_fingerprint": fingerprint, "sources": sources}
    template = {
        "schema_version": "1.0",
        "source_fingerprint": fingerprint,
        "sources": sources,
        "metadata": {},
        "sections": [],
        "translation_answers": [],
        "missing_material": [],
    }
    (output_dir / "source-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output_dir / "source-text.txt").write_text("\n\n".join(text for _, _, text in raw_sources) + "\n", encoding="utf-8")
    (output_dir / "exam-ledger.template.json").write_text(json.dumps(template, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"fingerprint": fingerprint, "sources": sources, "reused_ledger": reused_ledger, "warnings": []}


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare source-fingerprinted phrase-collection inputs")
    parser.add_argument("paths", nargs="+", type=Path, help="DOCX, TXT, MD, PDF, or DOC source files in source order")
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--roles", nargs="+", help="optional source roles in the same order as paths")
    args = parser.parse_args()
    try:
        result = prepare_sources(args.paths, args.output_dir, args.roles)
    except (OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        raise SystemExit(1)
    print(json.dumps({"ok": True, **result}, ensure_ascii=False))


if __name__ == "__main__":
    main()
