# slidev-maker

**Vibe Slide Making for [Slidev](https://sli.dev)**.

Generate decks, review them visually, select semantic components, and keep your working terminal on the same page.

中文说明见 [README.zh-CN.md](./README.zh-CN.md).

## Why this exists

Most slide workflows still split into two disconnected tools:

- a browser page for looking at slides
- a terminal or agent app for actually changing them

`slidev-maker` combines them into one working surface:

- the center shows the real rendered Slidev page
- the left side exposes a semantic component tree
- the right side keeps your terminal, local agent launchers, workspace shortcuts, and SSH targets

That is the core idea behind `Vibe Slide Making`: stay in flow while making slides.

## What it includes

- `CLI generator`: create Slidev decks from topics, outlines, or structured JSON/YAML.
- `Visual editor`: inspect a rendered Slidev page as a semantic component tree instead of raw HTML.
- `Real highlight`: selecting a component highlights the real Slidev element in-place.
- `Work terminal`: keep one shell next to the review page, then jump into local `codex`, local `claude`, or `ssh` from inside that shell.
- `Local-first deploy`: run on `127.0.0.1` for personal use, or bind to `0.0.0.0` for reverse-proxy deployment.

## Highlight

`Vibe Slide Making` is the project’s main public message:

- see the real slide
- select the exact semantic block you want to change
- write one local request
- continue immediately in the embedded terminal

No browser/terminal ping-pong.

## Screenshot

![Slidev Visual Editor overview](./docs/assets/visual-editor-overview-full.png)

## Quick start

```bash
git clone https://github.com/QIANSUIMINGMINGMING/slidev-maker.git
cd slidev-maker
npm install
npm run build
```

Start the visual editor locally:

```bash
npm run review:local
# or
./review-service/run-local.sh
```

Open:

```text
http://127.0.0.1:8611/
```

Use the bundled demo deck:

```text
/home/you/path/to/slidev-maker/examples/visual-editor-demo/slides.md
```

## Visual editor workflow

1. Build a Slidev deck from a local `slides.md`.
2. Browse the semantic tree in the left panel.
3. Click a row to single-select and focus a component.
4. Use checkboxes for multi-selection.
5. Write the edit request in the instruction box.
6. Inject the current selection context into the terminal.
7. Continue in the embedded shell without switching to a separate terminal app.

## GitHub status

Current remote:

```text
https://github.com/QIANSUIMINGMINGMING/slidev-maker
```

Current state on March 16, 2026:

- `origin/main` exists and is reachable
- the remote still points to the initial public release
- the new visual editor, embedded shell workflow, screenshots, and bilingual docs are local changes not pushed yet

### Work terminal

The visual editor keeps a single embedded shell open beside the Slidev review page. From that shell, you can:

- start local `codex`
- start local `claude`
- connect to a remote machine with `ssh`
- jump to a saved project workspace

Notes:

- the browser is not trying to become a full agent IDE
- the value is that you can review slides, select semantic components, and keep your terminal workflow in the same page
- complex TUIs can still render imperfectly because this is not yet a full terminal emulator

### Saved profiles

You can define your own workspaces, launch commands, and SSH targets in:

```text
review-service/profiles.json
```

Start from:

```text
review-service/profiles.example.json
```

The shape is:

```json
{
  "workspaces": [{ "label": "my-project", "path": "/abs/path/to/project" }],
  "commands": [{ "label": "Local Codex", "command": "codex --no-alt-screen" }],
  "ssh_targets": [{ "label": "gpu01", "target": "user@gpu01" }]
}
```

### Command overrides

You can also change the shell and shortcut commands without changing code:

```bash
export SLIDEV_EDITOR_CODEX_CMD='codex --no-alt-screen'
export SLIDEV_EDITOR_CLAUDE_CMD='claude'
export SLIDEV_EDITOR_SHELL_CMD='/bin/bash -i'
export SLIDEV_EDITOR_SSH_TEMPLATE='ssh {target}'
export SLIDEV_EDITOR_PROFILE_PATH='/abs/path/to/profiles.json'
```

## Local and public deployment

Run on localhost:

```bash
npm run review:local
```

Run on all interfaces:

```bash
npm run review:public
# or
./review-service/run-public.sh
```

The Python review service also accepts `HOST` and `PORT`:

```bash
HOST=127.0.0.1 PORT=8612 python3 review-service/server.py
```

## CLI generator

Generate slides from a topic:

```bash
node dist/index.js generate --topic "Kubernetes Architecture" --time 20m --theme seriph
```

Generate from an outline:

```bash
node dist/index.js generate --input examples/sample-outline.txt
```

Preview a deck:

```bash
npx slidev output/slides.md
```

Export:

```bash
npx slidev export output/slides.md --format pdf --output presentation.pdf
npx slidev export output/slides.md --format png --output slides-png
```

## Examples

- [examples/visual-editor-demo/slides.md](./examples/visual-editor-demo/slides.md): minimal deck for the visual editor.
- [examples/paper-to-slides/README.md](./examples/paper-to-slides/README.md): paper-to-deck example.
- [examples/sample-outline.txt](./examples/sample-outline.txt): outline input example.
- [examples/sample-slides.json](./examples/sample-slides.json): structured deck example.

## Repository layout

```text
src/                      CLI generator
review-service/           semantic visual editor + embedded shell service
examples/                 demo decks and input samples
templates/                default generation templates
skills/                   skill prompt for agent integrations
docs/assets/              screenshots used in the docs
```

## Roadmap

- Better semantic grouping for nested diagrams and SVG-heavy slides
- Native terminal rendering instead of plain PTY text streaming
- Direct edit write-back from selected component context to `slides.md`
- Demo site and short video walkthrough

## License

MIT
