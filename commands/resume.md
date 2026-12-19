---
description: Rebuild a resume into the NodeFlair Resume one page format and export it as a PDF
argument-hint: "[path to your current resume, or leave empty to paste it]"
---

Use the `nodeflair-resume` skill to rebuild the user's resume.

Source resume: $ARGUMENTS

If no source was given, ask the user to attach or paste their current resume (PDF, Word, LinkedIn export or plain notes) before doing anything else. Then follow the skill's workflow exactly: read the source, run the clarifying round as a table with proposed defaults, draft, build the PDF in the current working folder, and refine round by round.
