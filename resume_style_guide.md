# Resume Style Guide — Ahmed Bin Athar (RIK)
## For Automated Resume Builder

---

## VISUAL FORMAT

- **Font:** Charter serif (LaTeX) / Arial (Word/DOCX)
- **Font size:** 9.5-10pt body, 12-14pt name
- **Margins:** 0.4-0.5in top/bottom, 0.65in left/right
- **Border:** Full page box border (mdframed in LaTeX, page border in DOCX)
- **Page count:** 1 page preferred, 2 pages acceptable for senior roles ($80K+)
- **Color:** Black only, no color accents

---

## HEADER

- Name: Large, bold, centered
- Contact: Single line, centered, pipe-separated
- Format: `City | email | phone | linkedin.com/in/ahmed-rik | ahmedrikk.github.io`
- LinkedIn and GitHub written as full URLs, both clickable hyperlinks

---

## SECTION HEADERS

- Bold, UPPERCASE
- Full-width horizontal rule underneath
- Spacing: 6-8pt before, 2-3pt after

---

## JOB ENTRY FORMAT

```
Company Name, Location                    MM/YYYY -- MM/YYYY
Job Title (italics)
• Bullet
• Bullet
```

- Company bold, location inline, date right-aligned on same line
- Job title italic, directly below, no gap
- No space between company line and title line
- 6-8pt space before each new job entry

---

## BULLET STYLE — XYZ + STAR FORMAT

Every bullet must follow:
**What you did + Quantifiable result + Tool/skill used**

### Example
> Grew organic traffic 40% by executing an integrated content strategy across SEO, social, and editorial channels, tracked monthly via Google Analytics and Ahrefs.

### Rules
- Start with a strong action verb
- Include a % or number metric in every bullet where possible
- Name the specific tool used
- No em dashes anywhere — use commas or "and" instead
- Use % symbol, not the word "percent"
- No bullet longer than 2.5 lines

---

## SECTIONS ORDER

1. Work Experience
2. Skills
3. Freelance / Creative Work
4. Education

---

## SKILLS SECTION FORMAT

No bullets. Bold label followed by comma-separated values on same line:

```
Video Production: Directing, Cinematography, Color Grading...
Editing and Design: Adobe Premiere Pro, DaVinci Resolve...
```

---

## EDUCATION FORMAT

```
University Name, Location                 YYYY -- YYYY
Degree, Field of Study (italics)
```

- No bullets
- No GPA unless exceptional
- No extra spacing between entries

---

## CONTENT RULES

- No summary section
- No objective statement
- No photo
- No references line
- No em dashes anywhere in document
- Reverse chronological order
- ATS-friendly: no tables, no columns, no text boxes (except outer border)
- Every metric must be interview-defensible
- No inflated titles
- Contract roles must say "(Contract)" in title
- Use % not "percent"
- No AI watermark language: "dynamic," "passionate," "results-driven," "leverage," "synergy"

---

## KEY METRICS — INTERVIEW DEFENSIBLE

| Metric | Defense |
|--------|---------|
| 40% traffic growth | Google Analytics baseline vs end of tenure |
| 30% engagement growth | Time on page, shares, comments tracked monthly |
| 2,000+ content assets | Content calendar, ~40-50 pieces/week over 2 years |
| 45% client revenue growth | Quarterly client reporting, averaged across accounts |
| 50+ campaigns | Project log across 3-year tenure at Rikovations |
| $50K budget managed | Annual production spend at Rikovations |
| 85%+ quality scores | Meta internal annotation dashboard |
| 120K+ video views | YouTube Studio cumulative across all films |
| 15+ festival selections | Official selection count across all films |
| 30% ramp time reduction | Briefing rounds reduced from 3 to 1 via brand playbook |
| 2 promotions in 8 weeks | Trainee to Production to Jr. Team Lead at Meta |

---

## LATEX STACK

```latex
\documentclass[10pt,letterpaper]{article}
\usepackage{charter}          % Charter serif font
\usepackage[margins]{geometry} % Page margins
\usepackage{mdframed}         % Full page box border
\usepackage{enumitem}         % Bullet control — noitemsep, topsep=0pt
\usepackage{hyperref}         % Clickable links — urlcolor=blue
\usepackage{titlesec}         % Section header formatting

% Section format
\titleformat{\section}{\normalfont\bfseries\uppercase}{}{0em}{}
\titlespacing{\section}{0pt}{6pt}{2pt}

% Bullet list settings
\setlist[itemize]{noitemsep, topsep=0pt, leftmargin=1.3em, parsep=0pt, itemsep=0pt}

% Box border
\begin{mdframed}[linewidth=0.8pt, innerleftmargin=6pt, innerrightmargin=6pt, innertopmargin=4pt, innerbottommargin=4pt]
```

---

## DOCX / NODE.JS STACK

```javascript
// Package: npm install -g docx

const { Document, Packer, Paragraph, TextRun, AlignmentType,
        LevelFormat, BorderStyle, TabStopType, ExternalHyperlink } = require('docx');

// Page size: US Letter
size: { width: 12240, height: 15840 } // DXA units

// Margins
margin: { top: 720, bottom: 720, left: 936, right: 936 } // ~0.5in / 0.65in

// Font: Arial throughout, size 19-20 (9.5-10pt)

// Bullet config
numbering: {
  config: [{
    reference: "bullets",
    levels: [{
      level: 0,
      format: LevelFormat.BULLET,
      text: "\u2022",
      alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 540, hanging: 260 } } }
    }]
  }]
}

// Section header: bold UPPERCASE with bottom border
border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: "000000", space: 1 } }

// Date alignment: RIGHT tab stop at content width
tabStops: [{ type: TabStopType.RIGHT, position: 8640 }]

// Clickable links
new ExternalHyperlink({ link: "https://...", children: [new TextRun({ style: "Hyperlink" })] })
```

---

## TITLE RULES BY ROLE TYPE

| Role Type | Use This Title |
|-----------|---------------|
| Meta Reality Labs | Digital Content Review Specialist (Contract) |
| Meta (AI reframe) | AI Data Operations and Generative Media Specialist |
| Rikovations creative | Senior Video Producer and Client Relations Manager |
| Rikovations marketing | Marketing Manager |
| My Otaku World | Senior Content and Marketing Manager |
| Cotton Connection | Digital Marketing Manager |
| Concordia | AV and Technical Support Specialist |

---

## WHAT TO NEVER DO

- No em dashes anywhere
- No percent spelled out — always %
- No "Award-Winning" unless named industry award
- No "Creative Director" at Rikovations
- No Salesforce unless certified or hands-on
- No vague bullets without metrics
- No summary section
- No AI watermark language
- No unicode bullets in DOCX — use LevelFormat.BULLET
- No WidthType.PERCENTAGE in tables — use DXA only
- No \n in DOCX — use separate Paragraph elements

---

## AUTOMATED BUILDER LOGIC

```
INPUT:
  - Job description (text)
  - Target role type (marketing / video / AI / creative / LGBTQ+)
  - Seniority level (entry / mid / senior)

PROCESS:
  1. Extract keywords from JD
  2. Match keywords to master experience bank
  3. Select top 3-4 bullets per role based on keyword overlap
  4. Rewrite bullets in XYZ format using matched keywords
  5. Reorder sections based on role type
  6. Swap job titles based on title rules table above
  7. Render in LaTeX (PDF) and DOCX

OUTPUT:
  - resume.pdf
  - resume.docx
```

---

## MASTER EXPERIENCE BANK

### Meta Reality Labs
- 85%+ quality scores on creative content evaluation
- 500+ assets evaluated weekly
- 2 promotions in 8 weeks
- Applied narrative frameworks to multimodal AI outputs
- Defined LLM content quality benchmarks

### My Otaku World
- 40% organic traffic growth
- 30% audience engagement increase
- 2,000+ content assets managed
- 30% publishing output increase
- Weekly performance reporting via GA4 and SEMrush

### Rikovations
- 50+ client campaigns
- 45% average client revenue growth
- Team of 4 managed
- $50K annual budget
- 15+ new client onboardings
- 30% ramp time reduction
- Zero missed deadlines over 3 years

### Cotton Connection
- 15% eCommerce sales increase
- 20% web traffic growth
- 6-month tenure

### Concordia AV
- Multi-building AV coordination
- Faculty event and lecture recording
- Grant application video support
- Broadcast-quality output

### Filmmaker
- 4 short films
- 15+ international festival selections
- Can 9 TV broadcast, 3 repeat airings
- 120K+ cumulative views
- Adobe Premiere Pro, DaVinci Resolve, Final Cut Pro
- Rekhta — Honorable Mention Cine Pobre 2024
- Mann Ki Hastam — 15+ selections
- 117-page feature screenplay Bulleyah
- 2nd place Mandi Theater Contest 2025

### AI Projects
- QuranAI / AIQuran — RAG app, Claude API, vector database, React/TypeScript
- Pixel Pulse — Groq LLM, Supabase Edge Functions, React/TypeScript

---

*Last updated: April 2026*
