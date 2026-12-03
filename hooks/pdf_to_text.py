#!/usr/bin/env python3
"""PreToolUse hook (matcher: Read): un PDF letto con il Read nativo manda ogni pagina come testo E
come immagine. Qui il Read viene riscritto (updatedInput) per puntare a un .txt estratto: nessun
blocco, nessun secondo giro. Tecnica da Riccardo Belli Contarini ("Come Risparmiare Tokens").

Vie d'uscita (un hook che trasforma i dati non deve mai chiudere la porta al dato vero):
1. PDF-immagine (meno di 200 caratteri a pagina): passa il PDF originale.
2. Serve il visivo (grafici, firme, layout): `touch ~/.claude/pdf-visual-once`, poi rileggi il PDF;
   il file viene cancellato e il PDF passa intero una sola volta. Lo dice anche l'intestazione del .txt.
3. Estrazione fallita o libreria mancante: esce in silenzio e il Read normale fa il suo lavoro.

Stessa idea per Word, PowerPoint, Excel ed EPUB: il Read nativo non li legge, quindi vengono convertiti in
Markdown con Microsoft markitdown (`uv tool install "markitdown[pdf,docx,pptx,xlsx,xls]"`). Se markitdown manca
o la conversione fallisce, il Read normale fa il suo lavoro (via d'uscita 3).

Richiede pypdf (pip install pypdf), markitdown oppure pdftotext (poppler) per i PDF; markitdown per gli Office.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

MIN_CHARS_PER_PAGE = 200
CACHE = Path.home() / ".claude" / "pdf-text-cache"
SENTINEL = Path.home() / ".claude" / "pdf-visual-once"
MAX_AGE_DAYS = 30
OFFICE = {".docx", ".pptx", ".xlsx", ".xls", ".epub"}


def markitdown(path: Path):
    exe = shutil.which("markitdown")
    if not exe:
        return ""
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    try:
        out = subprocess.run([exe, str(path)], capture_output=True, text=True, encoding="utf-8",
                             errors="ignore", env=env, timeout=90)
    except (OSError, subprocess.SubprocessError):
        return ""
    return out.stdout if out.returncode == 0 else ""


def extract(pdf: Path):
    try:
        from pypdf import PdfReader
        r = PdfReader(str(pdf))
        pages = len(r.pages)
        body = "\n\n".join(f"--- pagina {i + 1} ---\n{(p.extract_text() or '').strip()}" for i, p in enumerate(r.pages))
        return pages, body, "pypdf"
    except Exception:
        pass
    body = markitdown(pdf)
    if body.strip():
        return max(body.count("") + 1, 1), body, "markitdown"
    exe = shutil.which("pdftotext")
    if exe:
        out = subprocess.run([exe, "-layout", str(pdf), "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if out.returncode == 0:
            return out.stdout.count("\f") + 1, out.stdout, "pdftotext -layout"
    return 0, "", ""


def clean_cache():
    cutoff = time.time() - MAX_AGE_DAYS * 86400
    try:
        with os.scandir(CACHE) as it:
            for entry in it:
                if entry.name.endswith(".txt") and entry.is_file(follow_symlinks=False):
                    try:
                        if entry.stat(follow_symlinks=False).st_mtime < cutoff:
                            os.unlink(entry.path)
                    except OSError:
                        pass
    except OSError:
        pass


def main():
    try:
        data = json.load(sys.stdin)
        if data.get("tool_name") != "Read":
            return 0
        tool_input = dict(data.get("tool_input") or {})
        pdf = Path(tool_input.get("file_path", ""))
        suffix = pdf.suffix.lower()
        if (suffix != ".pdf" and suffix not in OFFICE) or not pdf.is_file():
            return 0
        if suffix == ".pdf" and SENTINEL.exists():
            SENTINEL.unlink()
            return 0  # via d'uscita 2: PDF intero una volta sola

        st = pdf.stat()
        key = hashlib.sha1(f"{pdf.resolve()}|{st.st_mtime_ns}|{st.st_size}".encode()).hexdigest()[:16]
        CACHE.mkdir(parents=True, exist_ok=True)
        clean_cache()
        txt = CACHE / f"{key}.txt"
        if not txt.exists():
            if suffix in OFFICE:
                body = markitdown(pdf)
                if not body.strip():
                    return 0  # via d'uscita 3
                header = f"[Convertito da {pdf.name} in Markdown con markitdown. Immagini e formattazione non sono incluse.]\n\n"
            else:
                pages, body, how = extract(pdf)
                if pages == 0 or len(body) < MIN_CHARS_PER_PAGE * pages:
                    return 0  # via d'uscita 1 e 3
                header = (
                    f"[Testo estratto da {pdf.name}: {pages} pagine, metodo {how}. Le immagini del PDF NON sono incluse. "
                    f"Per vedere grafici, firme o layout: esegui `touch ~/.claude/pdf-visual-once` e rileggi il PDF originale.]\n\n"
                )
            fd = os.open(txt, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with open(fd, "w", encoding="utf-8") as f:
                f.write(header + body)
        pages_note = txt.read_text(encoding="utf-8", errors="ignore")[:120]
        tool_input["file_path"] = str(txt)
        tool_input.pop("pages", None)
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "updatedInput": tool_input,
            },
            "systemMessage": f"{pdf.name} letto come testo (cache {txt.name})."
            + (" Per il PDF visivo: touch ~/.claude/pdf-visual-once e rileggi." if suffix == ".pdf" else ""),
        }))
    except Exception:
        return 0  # via d'uscita 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
