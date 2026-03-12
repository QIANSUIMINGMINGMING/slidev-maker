# Paper-to-Slides Example: Pollux (OSDI'21)

This example demonstrates converting an academic paper into a slide deck.

**Paper:** Qiao et al. "Pollux: Co-adaptive Cluster Scheduling for Goodput-Optimized Deep Learning." OSDI 2021.

## Features demonstrated

- Section dividers (`layout: section`)
- Two-column layouts with content + diagrams
- Mermaid flowcharts embedded in slides
- Results table with comparison
- Speaker notes on every content slide
- Colored callout boxes (green/blue/red borders)
- Code blocks for configuration examples

## Preview

```bash
cd ../../
npx slidev examples/paper-to-slides/slides.md
```

## Export to PDF

```bash
npx slidev export examples/paper-to-slides/slides.md --format pdf --output examples/paper-to-slides/pollux-talk.pdf
```
