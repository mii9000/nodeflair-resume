# NodeFlair Resume

A Claude plugin that turns any resume into a sharp, one page, impact first resume through a short conversation, and exports it as a PDF.

**Sample:** [example_resume.pdf](skills/nodeflair-resume/examples/example_resume.pdf) (fictional person). **The format:** [format-rules.md](skills/nodeflair-resume/references/format-rules.md).

## For users

### Install

Download this repository from GitHub (Code, Download ZIP), then:

* **claude.ai or the Claude desktop app:** open [your plugins](https://claude.ai/customize/plugins/yours), choose Add, Upload plugin, and select the zip. Nothing else to install: Claude builds the PDF in its own sandbox.
* **Claude Code:** unzip it and start Claude Code with `claude --plugin-dir path/to/nodeflair-resume-main`. Your machine needs Python 3.8+ and Google Chrome, Chromium or Microsoft Edge.

### Use

* Attach your current resume and say "Use nodeflair resume to rebuild my resume."
* In Claude Code you can also run `/nodeflair-resume:resume path/to/my_resume.pdf`.

Claude asks a few questions with proposed defaults, drafts your resume, builds the PDF and refines it with you round by round.

## For contributors

### Build or check by hand

```
python3 skills/nodeflair-resume/scripts/build_resume.py my_data.json --check
python3 skills/nodeflair-resume/scripts/build_resume.py my_data.json resume.pdf --html resume.html
```

Start from [`resume_data.example.json`](skills/nodeflair-resume/templates/resume_data.example.json). The script needs only the Python standard library plus Chrome, Chromium or Edge (Playwright or WeasyPrint as fallbacks; set `RESUME_BROWSER` to pick a browser). Fonts are bundled.

### Tests

```
pip install -r requirements-dev.txt
pytest
```

Covers the data schema, the format rules, and the built PDF (one A4 page, bundled font embedded, text in the right order, page fill, shrink to fit). PDF tests skip when no browser is installed.

## License

MIT, see `LICENSE`. Bundled Liberation Sans fonts: SIL Open Font License 1.1, see `skills/nodeflair-resume/fonts/OFL.txt`.
