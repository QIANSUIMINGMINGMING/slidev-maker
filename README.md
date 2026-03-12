# slidev-maker

CLI tool for generating professional [Slidev](https://sli.dev) presentations from topics, outlines, or structured input. Supports AI-powered generation, SVG diagram creation, and multiple export formats.

Built as a [Claude Code](https://docs.anthropic.com/en/docs/claude-code) skill — invoke with `/slidev` in any Claude Code session.

## Features

- **Multiple input sources**: Generate from a topic (AI), plain-text outline, or JSON/YAML
- **AI-powered**: Uses OpenRouter API for slide generation and diagram creation
- **SVG diagrams**: Direct AI generation or reference-image-based diagram matching
- **Icon embedding**: Integrated Iconify icons (Material Design, Logos, Carbon, Tabler)
- **Speaker notes**: Auto-generated on every content slide
- **Progressive reveals**: `v-click` support for step-by-step disclosure
- **Rich layouts**: 11 Slidev layouts (cover, section, two-cols, quote, fact, etc.)
- **Export**: PDF, PNG (all slides), PPTX via Playwright
- **Live preview**: Dev server with hot reload and presenter mode

## Quick Start

```bash
# Clone and install
git clone https://github.com/QIANSUIMINGMINGMING/slidev-maker.git
cd slidev-maker
npm install

# Build
npm run build

# Install Playwright for export (first time only)
npx playwright install chromium

# Generate from a topic
node dist/index.js generate --topic "Docker Basics" --time 15m

# Generate from an outline
node dist/index.js generate --input examples/sample-outline.txt

# Generate from JSON
node dist/index.js generate --input examples/sample-slides.json

# Preview live
npx slidev output/slides.md

# Export to PDF
npx slidev export output/slides.md --format pdf --output presentation.pdf

# Export all slides as PNG
npx slidev export output/slides.md --format png --output slides-png
```

## CLI Commands

### `generate` — Create slides

```bash
# From topic (AI-generated, requires OPENROUTER_API_KEY)
node dist/index.js generate --topic "Kubernetes Architecture" --time 20m --theme seriph

# From outline file
node dist/index.js generate --input outline.txt --theme seriph --output ./output

# From JSON/YAML
node dist/index.js generate --input slides.json
```

**Options:**
| Flag | Description | Default |
|------|-------------|---------|
| `--topic` | Topic for AI generation | — |
| `--input` | Input file (outline/json/yaml) | — |
| `--time` | Presentation duration | `10m` |
| `--theme` | Slidev theme | `seriph` |
| `--slides` | Number of slides | auto (~2.5 min/slide) |
| `--output` | Output directory | `./output` |

### `export` — Convert to PDF/PNG/PPTX

```bash
node dist/index.js export --format pdf --input output/slides.md --output talk.pdf
node dist/index.js export --format png --input output/slides.md --output slides-png
```

### `preview` — Start dev server

```bash
node dist/index.js preview --input output/slides.md --port 3030
```

### `diagram` — Generate SVG diagrams

```bash
# Direct AI generation
node dist/index.js diagram --description "Microservice architecture" --style architecture

# With reference image (two-step: Gemini generates reference, then AI matches it)
node dist/index.js diagram --description "CI/CD pipeline" --reference --slide
```

## Input Formats

### Plain-text outline

```
# My Presentation

Introduction
  - What we'll cover
  - Why it matters

Main Topic
  - Key point A
  - Key point B
  - Code example

Conclusion
  - Summary
  - Next steps
```

### JSON

```json
{
  "config": { "theme": "seriph", "title": "API Design" },
  "slides": [
    { "layout": "cover", "title": "API Design Best Practices" },
    { "layout": "default", "title": "REST Principles", "bullets": ["Stateless", "Resource-based", "HTTP methods"] },
    { "layout": "center", "title": "Thank You!" }
  ]
}
```

### YAML

```yaml
config:
  theme: seriph
  title: API Design
slides:
  - layout: cover
    title: API Design Best Practices
  - layout: default
    title: REST Principles
    bullets:
      - Stateless
      - Resource-based
      - HTTP methods
```

## Writing Slides Directly

You can also write Slidev markdown directly. This is the most flexible approach:

```markdown
---
theme: seriph
title: My Talk
---

# My Talk

Subtitle here

---

# Key Points

- Point one
- Point two

<v-click>

- Revealed on click

</v-click>

---
layout: two-cols
---

# Left Column

Content here

::right::

# Right Column

More content

---
layout: center
---

# Thank You!
```

### Mermaid diagrams

````markdown
```mermaid
flowchart LR
    A[Input] --> B[Process] --> C[Output]
```
````

### Speaker notes

```markdown
# Slide Title

Content here

<!--
Speaker notes — visible in presenter mode (/presenter/)
-->
```

## Claude Code Integration

slidev-maker ships with a Claude Code skill file. To use `/slidev` in your Claude Code sessions:

```bash
# Copy the skill to your Claude Code skills directory
cp skills/slidev.md ~/.claude/skills/slidev.md
```

Then in any Claude Code session:
```
/slidev
```

The skill guides Claude through:
1. Gathering requirements (topic, duration, style)
2. Generating slides with proper structure
3. Adding speaker notes and progressive reveals
4. Integrating diagrams
5. Previewing and exporting

## Examples

### Academic paper presentation

See [`examples/paper-to-slides/`](examples/paper-to-slides/) for a complete example of converting a research paper into a slide deck. The example demonstrates:
- Section dividers with `layout: section`
- Results tables
- Two-column comparisons
- Mermaid flowcharts
- Speaker notes throughout

### Sample outline

See [`examples/sample-outline.txt`](examples/sample-outline.txt) — a TypeScript introduction outline that generates ~8 slides.

### Sample JSON

See [`examples/sample-slides.json`](examples/sample-slides.json) — an API design talk with 7 slides including code blocks.

## Architecture

```
src/
├── ai/                # AI integration (OpenRouter)
│   ├── provider.ts    # AIProvider interface
│   ├── openrouter.ts  # OpenRouter API client
│   └── prompts.ts     # Slide generation prompts
├── cli/
│   └── commands.ts    # CLI commands (generate, export, preview, diagram)
├── diagrams/          # SVG & diagram generation
│   ├── svg-generator.ts  # AI SVG generation
│   ├── nanobanana.ts     # Reference image generation (Gemini)
│   └── iconify.ts        # Icon embedding
├── generators/        # Output generation
│   ├── markdown.ts    # Slidev markdown formatter
│   ├── frontmatter.ts # YAML frontmatter builder
│   └── layouts.ts     # Layout template functions
├── parsers/           # Input parsing
│   ├── outline.ts     # Plain text outline parser
│   └── json.ts        # JSON/YAML parser
├── types/
│   └── slides.ts      # TypeScript interfaces
└── index.ts           # Entry point
```

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENROUTER_API_KEY` | For AI features | [OpenRouter](https://openrouter.ai/) API key |

AI features (topic generation, diagram generation) require an OpenRouter API key. Outline and JSON/YAML input work without it.

## Requirements

- Node.js >= 18
- npm
- Playwright Chromium (for PDF/PNG export, installed via `npx playwright install chromium`)

## License

MIT
