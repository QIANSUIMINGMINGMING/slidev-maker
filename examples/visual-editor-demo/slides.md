---
theme: seriph
title: Slidev Visual Editor Demo
info: Minimal demo deck for the slide component editor
class: text-center
---

<div class="h-full flex flex-col justify-center px-8" data-comp-id="demo-root">
  <div class="uppercase tracking-[0.35em] text-xs text-stone-500" data-comp-id="demo-kicker">Demo</div>
  <h1 class="mt-4 text-5xl font-black text-slate-900" data-comp-id="demo-title">Slidev Visual Editor</h1>
  <p class="mt-4 text-xl text-stone-600" data-comp-id="demo-summary">
    Select semantic components from the left tree, highlight them in place, then send local edit context to an agent backend.
  </p>
  <div class="grid grid-cols-3 gap-4 mt-10 text-left" data-comp-id="demo-cards">
    <div class="rounded-3xl border border-stone-200 bg-white p-5 shadow-sm" data-comp-id="demo-card-1">
      <div class="font-bold text-slate-900">Tree-first selection</div>
      <div class="mt-2 text-sm text-stone-600">Single-click focuses one component. Checkboxes build multi-select.</div>
    </div>
    <div class="rounded-3xl border border-stone-200 bg-white p-5 shadow-sm" data-comp-id="demo-card-2">
      <div class="font-bold text-slate-900">Pixel highlight</div>
      <div class="mt-2 text-sm text-stone-600">The editor highlights the actual Slidev element instead of drawing a fake box layer.</div>
    </div>
    <div class="rounded-3xl border border-stone-200 bg-white p-5 shadow-sm" data-comp-id="demo-card-3">
      <div class="font-bold text-slate-900">Agent terminal</div>
      <div class="mt-2 text-sm text-stone-600">Shell, Codex, and Claude backends can be launched from the same review surface.</div>
    </div>
  </div>
</div>
