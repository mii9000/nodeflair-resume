# Format rules

## 1. Header
* Full name, centred, large and bold.
* One contact line, centred, separated by " • ": Country • email • phone • LinkedIn • GitHub or portfolio.
* Country only for location (no city). Keep at most two links so the line stays on one row.
* No title or tagline under the name unless the user asks for one.

## 2. Highlights (three bullets)
* Exactly three bullets directly under the header, no section heading.
* They answer "what does this person bring?" like a movie log line. They must not repeat experience bullets word for word.
* A good set covers three different angles, for example:
  * Strength: "Backend engineer who turns slow, fragile services into fast and dependable ones"
  * Signature achievement: "Shipped a real time payments feature used by over 50,000 small businesses"
  * Working style: "Writes clear code and clear docs, and makes every on call shift a little quieter"
* No trailing full stops on bullets.

## 3. Core skills
* Heading: CORE SKILLS.
* One paragraph, items separated by " | ". Broad skills first, then domain skills, then tools and languages.
* Merge overlapping items ("REST APIs" and "API Development" become "API Design"). Drop generic or dated items the user does not want to be hired for.

## 4. Experience
* Heading: EXPERIENCE. Most recent role first.
* Headline: `Position, Company | Country | YYYY - YYYY` (or `YYYY - Present`). Position and company in bold, country and years in regular weight. Hyphen with spaces between years. If a role started and ended in the same year, show the single year.
* Line 2: one sentence role description, no label, ending with a full stop. Describe scope (team, product, ownership), not achievements.
* Then bullets, ordered from most to least impactful. Each bullet:
  * starts with a strong past tense action verb, such as Shipped, Built, Designed, Automated, Reduced, Cut, Led, Launched, Migrated, Scaled; never "Worked on", "Helped", "Responsible for" or "Assisted",
  * ends with the impact, ideally a number: "..., used daily by 40 dispatchers", "..., saving 10 hours a week", "..., cutting p99 latency from 900 ms to 210 ms",
  * fits on one line where possible,
  * has no trailing full stop.
* 2 bullets per role by default; up to 4 for the most recent role if the user asks.
* Formula: `<verb> <what> <how or for whom>, <impact with a number>`, for example "Automated nightly data exports with a Go service, saving the support team 10 hours a week".
* Leave a 7 pt gap between roles so each block reads on its own.

## 5. Education
* Heading: EDUCATION. Only the most recent degree, unless the user asks for more.
* Headline: `Degree | Institution | YYYY` with the graduation year. Leave the year out if the user prefers (set `year` to an empty string). No GPA.
* Optional single line for honours or scholarships.

## 6. Recommendation(s)
* Heading: RECOMMENDATION (or RECOMMENDATIONS for more than one). If the user gives a link to their recommendations page (for example LinkedIn), set `recommendations_url`: the heading becomes a blue link with a ↗ arrow.
* Quote in italics inside double quotes, then `Name, Title, Company` in regular weight on the next line.
* Two recommendations by default; add a third only if the page still fits. Pick a mix: a former manager, a peer or report, a senior stakeholder.
* Trim long recommendations to their strongest one or two sentences. Do not reword them.

## 7. Layout and typography (implemented by the template; listed so you know what to expect)
* A4 or Letter, exactly one page, at least about 70% full. If the build script reports an underfilled page, suggest a bullet for the most recent role or another recommendation.
* Font: Liberation Sans, bundled in `fonts/` (SIL Open Font License), so nothing needs installing. Arial is the fallback.
* Body 9.0 pt, line pitch 13.5 pt (1.5 ratio). Name 18 pt. If the content spills onto a second page the build script steps the body down by 0.2 pt, not below 8.0 pt.
* Margins: 17 pt top, 27 pt left and right, 14 pt bottom.
* Section headings: bold, uppercase, body size, thin rule underneath, 7 pt above and 4 pt below.
* Content under a heading indented 4.8 pt; bullet text indented a further 22 pt with round bullets everywhere (highlights included).
* 7 pt gap between experience blocks; no extra gap inside a block.
* Tune `style` in the data file (font size, gap, minimum font size) rather than editing the CSS.

## 8. Writing style
* No first person pronouns in bullets.
* Prefer numbers over adjectives. Use digits ("6 services", "30%").
* Avoid clichés ("results driven", "team player"). Show it with evidence instead.
* Keep spelling consistent (American or British) across the page.

## 9. Data file

See `templates/resume_data.example.json`. Required: `name`, `contact`, `highlights`, `skills`, `experience` (each with `title`, `company`, `country`, `start`, `end`, `summary`, `bullets`), `education` (each with `degree`, `school`, optional `year` and `note`). Optional: `recommendations` (each with `quote`, `name`, `title`, `company`), `recommendations_url`, `page_size` (A4 or Letter), `style`. The `--check` flag of the build script validates all of this.
