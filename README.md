# Build, Ship, Get Hired: The Data Projects Handbook

*Twelve real-world data projects on Microsoft Azure that cover every DP-900 skill by building, from mini to major, step by step and explained line by line.*

**Written by Raushan Ranjan (MCT)** · [LinkedIn](https://www.linkedin.com/in/raushanranjan) · [GitHub](https://github.com/raushan1107) · [RR Skillverse](https://rrskillverse.in) · Build-along videos: [Engineering Projects with Raushan](https://www.youtube.com/@engineeringprojectswithraushan) · Concept lessons: [@rrskillverse](https://www.youtube.com/@rrskillverse)

This handbook is the hands-on companion to [Data, Decoded: The Practical Data Fundamentals Handbook](https://raushan1107.github.io/DP-handbook-by-raushanranjan/). Read a chapter there, then build the matching project here. It follows the skills measured in **DP-900: Azure Data Fundamentals**, and its later projects bridge to DP-300, DP-420, DP-600, DP-700 and PL-300. It is an independent learning resource and is not affiliated with or endorsed by Microsoft.

## Who it's for
College students, career switchers and DP-900 learners who want to understand data concepts by doing them, and finish with projects they can show on GitHub and a resume. No professional experience is assumed.

## How the handbook is organised

| Part | What you do |
|---|---|
| **Start here** | How pages work, the RR Data Studio story, the DP-900 map (every exam skill → a project), building responsibly with AI coding assistants |
| **Setup** | Azure and GitHub accounts, VS Code / Python / Git / data extensions, your Azure resource group and naming plan, budget alerts, publishing to GitHub |
| **Mini projects (M1–M6)** | One DP-900 area each: data shapes and formats, relational design and SQL, Azure SQL, Azure Storage, Cosmos DB, Power BI |
| **Minor projects (N1–N4)** | Ingestion pipeline (Data Factory), Fabric lakehouse, real-time analytics, data security and governance |
| **Major projects (P1–P2)** | An end-to-end analytics platform and a student-success hub |

The projects build **one data platform, layer by layer**: a raw export (M1) → a relational database (M2) → in the cloud (M3) → a data lake (M4) → documents (M5) → a dashboard (M6) → pipelines, a lakehouse, streaming and security (N1–N4) → complete platforms (P1–P2).

Every project solves a problem for one of three clients: **BrightPath Institute** (education), **ShopNest** (e-commerce) and **RR Skillverse Careers** (careers).

## Release plan

| Release | Contents | Status |
|---|---|---|
| 1 | Start here (incl. DP-900 map), Setup S0–S5, M1 Data Shapes Explorer, M2 Enrolment Database | ✅ Released |
| 2 | M3–M6 (Azure SQL, Storage, Cosmos DB, Power BI): completes the DP-900 core | ✅ Released |
| 3 | N1–N4 (Data Factory pipeline, Fabric lakehouse, real-time analytics, data security) | ✅ Released |
| 4 | P1–P2 (ShopNest Analytics Platform, BrightPath Student Success Hub) | ✅ Released |

## Run locally
The handbook is plain HTML, CSS and JavaScript, with no build step. Either double-click `index.html`, or serve the folder:

```bash
python -m http.server 8000
# open http://localhost:8000
```

## Maintaining
The full, tested code for each project lives in `code/<project>/`. Pages show that code through markers, so the page and the code can't drift apart. After changing any file in `code/`, run:

```bash
python tools/sync_code.py
python tools/check_site.py     # aim for: problems: 0
```

See [AUTHORING.md](AUTHORING.md) for the page template and conventions.

## Publish with GitHub Pages
1. Push this folder to a GitHub repository (for example `data-projects-handbook`).
2. Repository **Settings → Pages → Build and deployment → Source: Deploy from a branch**, branch `main`, folder `/ (root)`.
3. The site appears at `https://<username>.github.io/<repository>/` within a few minutes. `.nojekyll` makes GitHub serve the files as they are.

## Folder map
```
index.html                 home: what this handbook is, project map, DP-900 coverage, release plan
start/                     how-to-use, story, dp900-map, ai-assistants
setup/                     index (checklist), accounts, tools, azure-home, costs, github-publish
projects/                  index + one page per project
code/<project>/            complete, tested code for each project (what learners push to GitHub)
assets/css/book.css        design system (shared with the AI Projects Handbook)
assets/js/book.js          navigation (site map), theme, copy buttons, tabs, checklists, architecture player, Python/SQL highlighting
tools/sync_code.py         injects code/ files into pages
tools/check_site.py        finds broken links, anchors, diagrams and tags
```

## Licence and citation
© Raushan Ranjan. All companies, people and data in the projects (BrightPath Institute, ShopNest and their records) are fictional.
Cite as: Ranjan, R. (2026). *Build, Ship, Get Hired: The Data Projects Handbook*. RR Skillverse.
