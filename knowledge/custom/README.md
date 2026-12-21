# Custom & Arabic Legal Knowledge Drop-In Folder

Place any additional Arabic, French, or English legal documents (`.md`, `.txt`, `.json`) here, or ingest them with:

```bash
python -m src.ingest --file path/to/arabic_law_notes.txt --title "ملخص قانون المالية" --laws "LF 2026"
```

or via the Web UI **"Add Arabic / Custom Knowledge"** drawer.
The ingestion engine automatically splits Arabic legal texts by `المادة` (Article), `الفصل`, or Markdown headings, normalizes Arabic spelling/numerals, and updates the searchable index immediately.
