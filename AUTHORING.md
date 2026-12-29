# Authoring guide

How to add a project page so it matches the rest of the handbook.

## 1. Add it to the navigation
In `assets/js/book.js`, find the `NAV` array and set the project's `status` to `"live"`. The sidebar and the previous/next links update automatically. Also update the cards on `index.html`, the status chips on `projects/index.html`, the release plan in `index.html` and `README.md`, and turn the project's rows in `start/dp900-map.html` into links.

## 2. Write and test the code first
Create `code/<project-id>/` with the full, working project:
`README.md` (recruiter-ready template), `AGENTS.md`, `.gitignore` (with `.env` and any generated data or `*.db`), `.env.example` (only when the project has settings), `requirements.txt` (pinned to a major version), plus the source code and SQL.
Test it before writing the page. M1 and M2 were tested end to end through Streamlit's `AppTest`: every tab, every button, the read-only query box, each constraint violation, and the transaction demo with and without the simulated crash.

Data rules:
- Generated data uses a fixed seed, so learners' numbers match the page. Commit the generator, not the output.
- Small source files the project needs (such as M2's spreadsheet) are committed.
- Any number quoted on a page ("22 students", "Parquet ≈ 644 KB") must come from running the reference code.
- Timings are machine-dependent: quote the pattern, show sample output labelled "timings will differ", and always warm up before timing.

## 3. Page skeleton
Copy `projects/mini-02-enrolment-db.html` and keep the section order:

1. Project card (`.meta-strip`): time, level, Azure cost, industry, **role** (analyst / DBA / engineer), **DP-900 area**
2. 🏢 The brief (`.callout.story`): the client's problem in their words, plus Raushan's note
3. 🎯 What you will build: features, and "In an interview, you can say…"
4. 📖 Learn the concepts first (`.learn-links`): the Microsoft Learn DP-900 module(s) (`a.ms`), product docs, the video (`a.yt`), then the 3–5 key ideas as cards
5. 🧰 Tech stack (each tool with *why*) and a prerequisites `ul.checklist` linking to the Setup pages
6. 🗺️ Architecture (`figure.arch[data-arch]` + JSON steps) following the data, then a **Why this design?** table: decision / chose / alternatives / why
7. 🛠️ Build it step by step (`ol.steps`): one action per step, a `.you-should-see` check, Windows/macOS `.tabs[data-remember]` where commands differ
8. 🔍 Understand the code (`.walkthrough` rows: SQL or Python left, explanation right; name the DP-900 concept each one proves)
9. 🤖 Build it with an AI assistant (`.prompt-box`): role and goal, pinned stack, files, rules, definition of done
10. 🧪 Test it (checks with known answers), 🛟 Troubleshooting (`details.fix`), ❓ Quick check (`details.check`, written in DP-900 question style)
11. 🧹 Clean up: what to delete (flag anything billed per hour), what to keep for the next project
12. 🚀 Ship it: steps, resume bullet, LinkedIn post idea
13. 🌱 Take it further: Easy / Medium / Stretch cards, then "Coming next"

## 4. Showing code
Never paste project code into a page by hand. Use markers and run the sync script:

```html
<pre data-file="db.py"><code class="lang-py"><!--code:mini-02-enrolment-db/db.py--><!--/code--></code></pre>
<pre data-file="sql/schema.sql"><code class="lang-sql"><!--code:mini-02-enrolment-db/sql/schema.sql--><!--/code--></code></pre>
```
```bash
python tools/sync_code.py
python tools/check_site.py     # broken links, anchors, diagram ids, unclosed tags
```
Highlighting is available for `lang-py`, `lang-sql` and `lang-sh`. Walkthrough snippets are short hand-written excerpts with `data-nocopy`.

## 5. Architecture diagrams
Inline SVG inside `<figure class="arch" data-arch>`. Give each box `class="node"` (plus `azure`, `local` or `secret`) and an `id`. Give each connector `class="link"` and an `id`. Add a `<script type="application/json" class="arch-steps">` list of `{"on": [ids], "text": "html"}`; the player in `book.js` adds the Play/Prev/Next controls. Use `class="flow"` for always-animated paths. Include the `<defs><marker id="arrow">` block in every SVG. Data diagrams should read left to right: source → store → process → serve.

## 6. Writing rules
- British spelling (organise, normalise, licence) to match the other handbooks.
- Assume nothing: every account, install and click is either explained or linked to Setup.
- Bold for UI labels (**Create**), `code` for names, values and commands, `&lt;placeholder&gt;` for values the learner replaces. SQL keywords in CAPITALS.
- Every architectural choice says why, and names the alternative.
- Cite Microsoft Learn for portal steps and warn that labels change. Never invent prices or free-tier amounts; link the pricing or free-offer page.
- Never show real passwords, keys or connection strings. Fictional companies and people only.
- Keep the DP-900 map honest: link to the official study guide and tell readers to check it.
