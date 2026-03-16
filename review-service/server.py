#!/usr/bin/env python3
"""Interactive Slidev review service with component tree and region selection."""

from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import pty
import re
import shlex
import shutil
import subprocess
import threading
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", "8611"))
SLIDEV_ROOT = Path(
    os.environ.get("SLIDEV_REVIEW_ROOT", str(Path.home() / "weekend_projects" / "slidev-maker"))
).expanduser()
SERVICE_ROOT = Path(__file__).resolve().parent
CACHE_ROOT = SERVICE_ROOT / "cache"
STAGE_ROOT = SLIDEV_ROOT / ".review-stage"
NPX_BIN = (
    shutil.which("npx")
    or str(Path.home() / ".nvm" / "versions" / "node" / "v24.13.0" / "bin" / "npx")
)
EXTRA_SOURCE_ROOTS = [
    Path(item).expanduser()
    for item in os.environ.get("SLIDEV_EDITOR_SOURCE_ROOTS", "").split(os.pathsep)
    if item.strip()
]
SOURCE_ROOTS = [
    SLIDEV_ROOT / "output",
    SLIDEV_ROOT / "examples",
    *EXTRA_SOURCE_ROOTS,
]
SOURCE_LIMIT = 200
TERMINAL_LOCK = threading.Lock()
TERMINAL_SESSIONS: dict[str, dict] = {}
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")


def backend_command_from_env(env_name: str, default: str) -> list[str]:
    value = os.environ.get(env_name, default)
    return shlex.split(value)


SHELL_COMMAND = backend_command_from_env("SLIDEV_EDITOR_SHELL_CMD", "/bin/bash -i")
LOCAL_CODEX_COMMAND = " ".join(backend_command_from_env("SLIDEV_EDITOR_CODEX_CMD", "codex --no-alt-screen"))
LOCAL_CLAUDE_COMMAND = " ".join(backend_command_from_env("SLIDEV_EDITOR_CLAUDE_CMD", "claude"))
SSH_TEMPLATE = os.environ.get("SLIDEV_EDITOR_SSH_TEMPLATE", "ssh {target}")
PROFILE_PATH = Path(
    os.environ.get("SLIDEV_EDITOR_PROFILE_PATH", str(SERVICE_ROOT / "profiles.json"))
).expanduser()

INDEX_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Slidev Visual Editor</title>
  <style>
    :root {
      --bg: #f4efe6;
      --paper: #fffaf2;
      --panel: rgba(255, 250, 242, 0.92);
      --ink: #1b1711;
      --muted: #6f665c;
      --line: #d9cdbb;
      --accent: #a24d2f;
      --accent-2: #245f73;
      --chip: #f1e4d0;
      --danger: #b4372f;
      --success: #2a704e;
      --shadow: 0 24px 80px rgba(53, 36, 14, 0.12);
      --font-ui: "Noto Sans CJK SC", "Source Han Sans SC", "PingFang SC", sans-serif;
      --font-mono: "JetBrains Mono", "SFMono-Regular", monospace;
    }
    * { box-sizing: border-box; }
    html, body { margin: 0; min-height: 100%; }
    body {
      background:
        radial-gradient(circle at top left, rgba(162, 77, 47, 0.12), transparent 24%),
        radial-gradient(circle at top right, rgba(36, 95, 115, 0.08), transparent 22%),
        linear-gradient(180deg, #f8f3eb 0%, #efe7da 100%);
      color: var(--ink);
      font-family: var(--font-ui);
    }
    .shell {
      padding: 18px;
      display: grid;
      gap: 16px;
      min-height: 100vh;
    }
    .hero, .panel {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 20px;
      box-shadow: var(--shadow);
      backdrop-filter: blur(10px);
    }
    .hero {
      padding: 18px 20px;
      display: grid;
      gap: 14px;
    }
    .hero-top {
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: start;
      flex-wrap: wrap;
    }
    .hero h1 {
      margin: 0;
      font-size: clamp(24px, 3vw, 36px);
      line-height: 1.08;
      letter-spacing: -0.03em;
    }
    .hero p {
      margin: 6px 0 0;
      max-width: 860px;
      color: var(--muted);
      line-height: 1.7;
    }
    .hero-actions {
      display: flex;
      gap: 10px;
      align-items: center;
      flex-wrap: wrap;
    }
    .controls {
      display: grid;
      grid-template-columns: minmax(0, 1.5fr) auto auto auto;
      gap: 10px;
      align-items: center;
    }
    .status-bar {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      align-items: center;
      color: var(--muted);
      font-size: 13px;
    }
    .chip {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 7px 10px;
      border-radius: 999px;
      background: var(--chip);
      color: #5d4638;
      border: 1px solid #e0cbb1;
      font-size: 12px;
    }
    .layout {
      display: grid;
      grid-template-columns: 320px minmax(0, 1fr) 360px;
      gap: 16px;
      min-height: calc(100vh - 188px);
    }
    .panel {
      padding: 16px;
      overflow: hidden;
      display: grid;
      gap: 12px;
    }
    .panel h2 {
      margin: 0;
      font-size: 16px;
    }
    .panel-head {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: center;
    }
    .panel-note {
      color: var(--muted);
      font-size: 13px;
      line-height: 1.6;
    }
    .tree-wrap, .meta-wrap {
      overflow: auto;
      min-height: 0;
      padding-right: 4px;
    }
    .tree-item {
      border: 1px solid transparent;
      border-radius: 12px;
      padding: 8px 10px;
      cursor: pointer;
      margin-bottom: 6px;
      transition: background 0.12s ease, border-color 0.12s ease, transform 0.12s ease;
    }
    .tree-item:hover {
      background: #f5ece0;
      border-color: #ddc5a9;
      transform: translateX(1px);
    }
    .tree-item.active {
      background: #f7e4d6;
      border-color: #d59065;
    }
    .tree-item.selected {
      background: #eef6f8;
      border-color: #9ec6d4;
    }
    .tree-item.active.selected {
      background: linear-gradient(180deg, #f7e4d6, #eef6f8);
      border-color: #b48261;
    }
    .tree-row {
      display: flex;
      gap: 8px;
      align-items: baseline;
      min-width: 0;
    }
    .tree-check {
      flex: 0 0 auto;
      margin-top: 1px;
      accent-color: var(--accent-2);
    }
    .tree-tag {
      font: 600 11px/1 var(--font-mono);
      color: var(--accent-2);
      text-transform: uppercase;
      flex: 0 0 auto;
    }
    .tree-label {
      font-size: 13px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .tree-meta {
      margin-top: 4px;
      color: var(--muted);
      font-size: 11px;
      font-family: var(--font-mono);
      padding-left: 20px;
    }
    .tree-empty, .empty-state {
      color: var(--muted);
      font-size: 14px;
      line-height: 1.7;
      padding: 12px 6px;
    }
    .canvas-panel {
      grid-template-rows: auto minmax(0, 1fr);
    }
    .canvas-toolbar {
      display: flex;
      gap: 10px;
      align-items: center;
      flex-wrap: wrap;
    }
    .canvas-frame {
      position: relative;
      min-height: 0;
      background:
        linear-gradient(180deg, rgba(255,255,255,0.7), rgba(249,245,239,0.4)),
        repeating-linear-gradient(
          90deg,
          rgba(195, 182, 164, 0.12) 0,
          rgba(195, 182, 164, 0.12) 1px,
          transparent 1px,
          transparent 20px
        ),
        repeating-linear-gradient(
          0deg,
          rgba(195, 182, 164, 0.1) 0,
          rgba(195, 182, 164, 0.1) 1px,
          transparent 1px,
          transparent 20px
        );
      border-radius: 18px;
      border: 1px solid var(--line);
      overflow: hidden;
    }
    iframe {
      border: 0;
      width: 100%;
      height: 100%;
      background: white;
      display: block;
    }
    .stat-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }
    .stat-card {
      border-radius: 14px;
      border: 1px solid var(--line);
      background: #fbf7f1;
      padding: 12px;
    }
    .stat-card .label {
      color: var(--muted);
      font-size: 12px;
      margin-bottom: 6px;
    }
    .stat-card .value {
      font-size: 20px;
      font-weight: 700;
      letter-spacing: -0.03em;
    }
    .selected-list {
      display: grid;
      gap: 8px;
    }
    .selected-item {
      padding: 10px 12px;
      border-radius: 12px;
      border: 1px solid #dfd1c0;
      background: #fcf8f2;
    }
    .selected-item strong {
      display: block;
      font-size: 13px;
    }
    .selected-item code {
      display: block;
      margin-top: 5px;
      font-size: 11px;
      color: var(--muted);
      font-family: var(--font-mono);
      white-space: pre-wrap;
      word-break: break-word;
    }
    .selected-item-head {
      display: flex;
      justify-content: space-between;
      gap: 10px;
      align-items: center;
    }
    .selected-item-head button {
      flex: 0 0 auto;
      border: 0;
      background: transparent;
      color: var(--accent);
      cursor: pointer;
      padding: 0;
      font-size: 12px;
    }
    textarea, input, button, select {
      font: inherit;
    }
    input[type="text"], input[type="number"], textarea, select {
      width: 100%;
      background: #fffdf9;
      color: var(--ink);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 11px 12px;
      outline: none;
    }
    input:focus, textarea:focus, select:focus {
      border-color: #b6825d;
      box-shadow: 0 0 0 3px rgba(182, 130, 93, 0.15);
    }
    textarea {
      min-height: 180px;
      resize: vertical;
      font-family: var(--font-mono);
      font-size: 12px;
      line-height: 1.6;
    }
    button {
      border: 1px solid var(--line);
      background: #fff9f2;
      color: var(--ink);
      border-radius: 12px;
      padding: 11px 14px;
      cursor: pointer;
      transition: transform 0.12s ease, border-color 0.12s ease, background 0.12s ease;
    }
    button:hover {
      border-color: #b6825d;
      transform: translateY(-1px);
    }
    button.primary {
      background: var(--accent);
      border-color: transparent;
      color: #fff8f2;
      font-weight: 700;
    }
    button.secondary {
      background: #eff4f5;
      border-color: #c4d7de;
      color: #18485a;
    }
    button.ghost {
      background: transparent;
    }
    .danger { color: var(--danger); }
    .success { color: var(--success); }
    .hint {
      font-size: 12px;
      color: var(--muted);
      line-height: 1.6;
    }
    .form-stack {
      display: grid;
      gap: 10px;
    }
    .terminal-shell {
      display: grid;
      grid-template-rows: auto minmax(0, 1fr) auto;
      gap: 10px;
      min-height: 420px;
      border: 1px solid var(--line);
      border-radius: 16px;
      background: #151920;
      overflow: hidden;
    }
    .terminal-bar {
      display: flex;
      justify-content: space-between;
      gap: 10px;
      align-items: center;
      padding: 10px 12px;
      background: #1c222c;
      border-bottom: 1px solid rgba(255,255,255,0.08);
    }
    .terminal-title {
      color: #f8efe4;
      font-size: 13px;
    }
    .terminal-actions {
      display: flex;
      gap: 8px;
      align-items: center;
      flex-wrap: wrap;
    }
    .terminal-actions button {
      border-color: rgba(255,255,255,0.14);
      color: #f8efe4;
      background: rgba(255,255,255,0.06);
    }
    .terminal-status {
      color: #9bc6d4;
      font: 600 11px/1 var(--font-mono);
    }
    .terminal-output {
      margin: 0;
      padding: 14px;
      overflow: auto;
      color: #e6edf3;
      font: 13px/1.6 var(--font-mono);
      white-space: pre-wrap;
      word-break: break-word;
    }
    .terminal-input-wrap {
      display: grid;
      gap: 8px;
      padding: 12px;
      border-top: 1px solid rgba(255,255,255,0.08);
      background: #171c24;
    }
    .terminal-input-wrap textarea {
      min-height: 100px;
      background: #0f141b;
      border-color: rgba(255,255,255,0.12);
      color: #e6edf3;
    }
    .terminal-input-actions {
      display: flex;
      justify-content: flex-end;
      gap: 8px;
      flex-wrap: wrap;
    }
    @media (max-width: 1400px) {
      .layout { grid-template-columns: 300px minmax(0, 1fr) 320px; }
    }
    @media (max-width: 1100px) {
      .layout { grid-template-columns: 1fr; }
      .controls { grid-template-columns: 1fr 1fr; }
      .canvas-panel { min-height: 620px; }
    }
  </style>
</head>
<body>
  <div class="shell">
    <section class="hero">
      <div class="hero-top">
        <div>
          <h1>Slidev Visual Editor</h1>
          <p>把 Slidev 页面当成可检查、可局部修改的语义组件树。左侧选组件，中间看真实高亮，右侧生成给 Agent 的局部编辑请求。</p>
        </div>
        <div class="hero-actions">
          <span class="chip">组件树</span>
          <span class="chip">树选局部</span>
          <span class="chip">层级 / 图层</span>
          <span class="chip">Agent 局部改写</span>
        </div>
      </div>
      <div class="controls">
        <input id="sourceInput" type="text" placeholder="输入 slides.md 的绝对路径，例如 /home/muxi/weekend_projects/slidev-maker/output/paper-download-slide.md">
        <button id="buildBtn" class="primary">构建 Slidev</button>
        <div style="display:flex; gap:10px; align-items:center;">
          <button id="prevSlideBtn" class="ghost" title="上一页">上一页</button>
          <input id="slideInput" type="number" min="1" value="1" title="当前页码">
          <button id="nextSlideBtn" class="ghost" title="下一页">下一页</button>
        </div>
        <button id="loadSlideBtn">打开当前页</button>
      </div>
      <div style="display:grid; grid-template-columns: 160px minmax(0,1fr); gap:10px; align-items:center;">
        <div class="hint">可直接选择已发现的 Slidev 源</div>
        <select id="sourceSelect">
          <option value="">选择一个已发现的 deck…</option>
        </select>
      </div>
      <div class="status-bar">
        <span id="statusText" class="chip">等待构建</span>
        <span id="deckText" class="chip">未加载 deck</span>
        <span id="backendText" class="chip">terminal: shell</span>
        <span class="chip">点击树节点 = 高亮组件</span>
        <span class="chip">当前原型只针对 Slidev 构建页</span>
      </div>
    </section>

    <section class="layout">
      <aside class="panel">
        <div class="panel-head">
          <div>
            <h2>组件树</h2>
            <div class="panel-note">单击一行 = 单选并聚焦。勾选复选框 = 加入或移出多选。优先使用 slide 中的 <code>data-comp-id</code>。</div>
          </div>
          <button id="refreshTreeBtn" class="ghost">刷新</button>
        </div>
        <div class="tree-wrap" id="treeWrap">
          <div class="tree-empty">先构建并打开一个 Slidev 页面。</div>
        </div>
      </aside>

      <main class="panel canvas-panel">
        <div class="panel-head">
          <div>
            <h2>画布</h2>
            <div class="panel-note">只通过左侧语义树做选择。画布只显示真实组件高亮，不再叠加额外盒子。</div>
          </div>
          <div class="canvas-toolbar">
            <span class="chip">真实像素高亮</span>
          </div>
        </div>
        <div class="canvas-frame" id="canvasFrame">
          <iframe id="deckFrame" src="about:blank" title="Slidev Canvas"></iframe>
        </div>
      </main>

      <aside class="panel">
        <div>
          <h2>Work Terminal</h2>
          <div class="panel-note">目标很简单：浏览器里同时有 review 页面和工作终端。你选组件、写要求，然后直接在右侧 shell 里继续跑 codex、claude 或 ssh 到服务器。</div>
        </div>
        <div class="meta-wrap">
          <div class="form-stack">
            <div>
              <div class="hint">给 Agent 的修改要求</div>
              <textarea id="instructionBox" spellcheck="false" placeholder="例如：把这两个卡片改成更大的图像对比，减少文字，每个卡片只保留 3 个关键词。"></textarea>
            </div>
            <div>
            <div class="hint">当前已选组件 <span id="selectionCount">0</span></div>
              <div class="selected-list" id="selectionList">
                <div class="empty-state">点击左侧组件树后会出现已选组件列表。</div>
              </div>
            </div>
            <div class="terminal-shell">
              <div class="terminal-bar">
                <div>
                  <div class="terminal-title">内置工作终端</div>
                  <div id="terminalStatus" class="terminal-status">disconnected</div>
                </div>
                <div class="terminal-actions">
                  <button id="injectContextBtn" class="ghost">插入上下文</button>
                  <button id="restartTerminalBtn" class="ghost">重启终端</button>
                </div>
              </div>
              <pre id="terminalOutput" class="terminal-output">正在连接终端…</pre>
              <div class="terminal-input-wrap">
                <div class="hint">快捷启动</div>
                <div style="display:grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap:8px;">
                  <button id="startCodexBtn" class="ghost">本地 Codex</button>
                  <button id="startClaudeBtn" class="ghost">本地 Claude</button>
                </div>
                <div class="hint">保存的工作区</div>
                <div style="display:grid; grid-template-columns: minmax(0,1fr) auto; gap:8px; align-items:center;">
                  <select id="workspaceSelect">
                    <option value="">选择工作区…</option>
                  </select>
                  <button id="openWorkspaceBtn" class="ghost">切换目录</button>
                </div>
                <div class="hint">保存的启动命令</div>
                <div style="display:grid; grid-template-columns: minmax(0,1fr) auto; gap:8px; align-items:center;">
                  <select id="commandProfileSelect">
                    <option value="">选择命令…</option>
                  </select>
                  <button id="runCommandProfileBtn" class="ghost">运行</button>
                </div>
                <div class="hint">保存的 SSH 目标</div>
                <div style="display:grid; grid-template-columns: minmax(0,1fr) auto; gap:8px; align-items:center;">
                  <select id="sshProfileSelect">
                    <option value="">选择 SSH 目标…</option>
                  </select>
                  <button id="connectSshProfileBtn" class="ghost">连接</button>
                </div>
                <div style="display:grid; grid-template-columns: minmax(0,1fr) auto; gap:8px; align-items:center;">
                  <input id="sshTargetInput" type="text" placeholder="例如：user@gpu01 或 root@10.20.30.1">
                  <button id="connectSshBtn" class="ghost">SSH 连接</button>
                </div>
                <textarea id="terminalInput" spellcheck="false" placeholder="输入 shell 命令，或先点“插入上下文”把当前组件选择和修改要求送进来。"></textarea>
                <div class="terminal-input-actions">
                  <button id="sendTerminalBtn">发送</button>
                </div>
              </div>
            </div>
            <div class="hint">建议工作流：单选或多选组件 -> 写修改要求 -> 插入上下文 -> 直接在这个终端里跑 codex / claude / ssh，不再来回切换终端应用和浏览器。</div>
          </div>
        </div>
      </aside>
    </section>
  </div>

  <script>
    const state = {
      deckName: null,
      deckBase: null,
      slideNo: 1,
      components: [],
      componentMap: new Map(),
      activeId: null,
      selectionIds: [],
      humanInstruction: '',
      payloadText: '',
      terminalSessionId: null,
      terminalPollTimer: null,
      quickCommands: {
        codex: 'codex --no-alt-screen',
        claude: 'claude',
        sshTemplate: 'ssh {target}',
      },
      profileData: {
        workspaces: [],
        commands: [],
        sshTargets: [],
      },
    };

    const meaningfulTags = new Set([
      'section', 'article', 'main', 'header', 'footer',
      'div', 'p', 'span', 'a', 'button',
      'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
      'img', 'picture', 'svg', 'g',
      'text', 'foreignobject', 'path', 'rect', 'circle', 'ellipse',
      'line', 'polyline', 'polygon', 'table', 'thead', 'tbody', 'tr', 'td', 'th',
      'ul', 'ol', 'li', 'code', 'pre'
    ]);

    const sourceInput = document.getElementById('sourceInput');
    const sourceSelect = document.getElementById('sourceSelect');
    const slideInput = document.getElementById('slideInput');
    const prevSlideBtn = document.getElementById('prevSlideBtn');
    const nextSlideBtn = document.getElementById('nextSlideBtn');
    const deckFrame = document.getElementById('deckFrame');
    const treeWrap = document.getElementById('treeWrap');
    const selectionList = document.getElementById('selectionList');
    const instructionBox = document.getElementById('instructionBox');
    const selectionCount = document.getElementById('selectionCount');
    const statusText = document.getElementById('statusText');
    const deckText = document.getElementById('deckText');
    const backendText = document.getElementById('backendText');
    const terminalStatus = document.getElementById('terminalStatus');
    const terminalOutput = document.getElementById('terminalOutput');
    const terminalInput = document.getElementById('terminalInput');
    const sshTargetInput = document.getElementById('sshTargetInput');
    const workspaceSelect = document.getElementById('workspaceSelect');
    const commandProfileSelect = document.getElementById('commandProfileSelect');
    const sshProfileSelect = document.getElementById('sshProfileSelect');

    function setStatus(text, tone='') {
      statusText.textContent = text;
      statusText.className = 'chip' + (tone ? ' ' + tone : '');
    }

    function setDeck(text) {
      deckText.textContent = text;
    }

    function setBackend(text) {
      backendText.textContent = `terminal: ${text}`;
    }

    function escapeHtml(text) {
      return String(text).replace(/[&<>"]/g, (char) => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
      })[char]);
    }

    function buildSlideUrl(slideNo) {
      if (!state.deckBase) {
        return 'about:blank';
      }
      return `${state.deckBase}/${slideNo}`;
    }

    function chooseDefaultSource(sources) {
      const preferredChecks = [
        (item) => item.path.includes('/examples/visual-editor-demo/slides.md'),
        (item) => item.path.includes('/output/paper-download-slide.md'),
        (item) => item.label.toLowerCase().includes('slides'),
      ];
      for (const check of preferredChecks) {
        const found = sources.find(check);
        if (found) {
          return found;
        }
      }
      return sources[0] || null;
    }

    function escapeCssValue(value) {
      if (window.CSS && typeof window.CSS.escape === 'function') {
        return window.CSS.escape(value);
      }
      return String(value)
        .split('\\\\').join('\\\\\\\\')
        .split('"').join('\\"');
    }

    async function loadSources() {
      const res = await fetch('/api/sources');
      const data = await res.json();
      sourceSelect.innerHTML = '<option value="">选择一个已发现的 deck…</option>' + data.sources
        .map((item) => `<option value="${escapeHtml(item.path)}">${escapeHtml(item.label)}</option>`)
        .join('');
      const defaultSource = chooseDefaultSource(data.sources);
      if (!sourceInput.value && defaultSource) {
        sourceInput.value = defaultSource.path;
        sourceSelect.value = defaultSource.path;
      }
    }

    async function loadTerminalPresets() {
      const res = await fetch('/api/terminal/presets');
      const data = await res.json();
      state.quickCommands = {
        codex: data.codex || state.quickCommands.codex,
        claude: data.claude || state.quickCommands.claude,
        sshTemplate: data.ssh_template || state.quickCommands.sshTemplate,
      };
    }

    function renderProfileSelect(selectEl, items, valueKey, labelKey, placeholder) {
      selectEl.innerHTML = `<option value="">${placeholder}</option>` + items
        .map((item) => `<option value="${escapeHtml(item[valueKey] || '')}">${escapeHtml(item[labelKey] || item[valueKey] || '')}</option>`)
        .join('');
    }

    async function loadProfiles() {
      const res = await fetch('/api/terminal/profiles');
      const data = await res.json();
      state.profileData = {
        workspaces: data.workspaces || [],
        commands: data.commands || [],
        sshTargets: data.ssh_targets || [],
      };
      renderProfileSelect(workspaceSelect, state.profileData.workspaces, 'path', 'label', '选择工作区…');
      renderProfileSelect(commandProfileSelect, state.profileData.commands, 'command', 'label', '选择命令…');
      renderProfileSelect(sshProfileSelect, state.profileData.sshTargets, 'target', 'label', '选择 SSH 目标…');
      if (state.profileData.workspaces.length && !workspaceSelect.value) {
        workspaceSelect.value = state.profileData.workspaces[0].path || '';
      }
    }

    async function buildDeck() {
      const slidePath = sourceInput.value.trim();
      if (!slidePath) {
        setStatus('请先输入 slides.md 路径', 'danger');
        return;
      }
      setStatus('正在构建 Slidev…');
      const res = await fetch('/api/build', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ slide_path: slidePath }),
      });
      const data = await res.json();
      if (!res.ok) {
        setStatus(data.error || '构建失败', 'danger');
        return;
      }
      state.deckName = data.deck_name;
      state.deckBase = `/workspace/${data.deck_name}`;
      setDeck(data.deck_name);
      setStatus('构建完成', 'success');
      await openSlide();
    }

    async function openSlide() {
      if (!state.deckBase) {
        setStatus('还没有可用的 deck，请先构建', 'danger');
        return;
      }
      state.slideNo = Math.max(1, Number(slideInput.value || '1'));
      slideInput.value = String(state.slideNo);
      deckFrame.src = buildSlideUrl(state.slideNo);
      setStatus(`正在载入第 ${state.slideNo} 页…`);
    }

    async function shiftSlide(delta) {
      slideInput.value = String(Math.max(1, Number(slideInput.value || '1') + delta));
      await openSlide();
    }

    function getIframeDocument() {
      return deckFrame.contentDocument;
    }

    function getIframeWindow() {
      return deckFrame.contentWindow;
    }

    function shorten(text, limit = 44) {
      const value = (text || '').replace(/\\s+/g, ' ').trim();
      if (!value) {
        return '';
      }
      return value.length > limit ? value.slice(0, limit - 1) + '…' : value;
    }

    function cssPath(el) {
      const parts = [];
      let node = el;
      while (node && node.nodeType === 1 && parts.length < 6) {
        const tag = node.tagName.toLowerCase();
        let part = tag;
        if (node.id) {
          part += `#${node.id}`;
          parts.unshift(part);
          break;
        }
        const cls = [...node.classList].filter((item) => item && !item.startsWith('v-')).slice(0, 2);
        if (cls.length) {
          part += '.' + cls.join('.');
        }
        const siblings = node.parentElement ? [...node.parentElement.children].filter((child) => child.tagName === node.tagName) : [];
        if (siblings.length > 1) {
          part += `:nth-of-type(${siblings.indexOf(node) + 1})`;
        }
        parts.unshift(part);
        node = node.parentElement;
      }
      return parts.join(' > ');
    }

    function humanizeCompId(compId) {
      return String(compId || '')
        .split('-')
        .filter(Boolean)
        .map((part) => /^\d+$/.test(part) ? `#${part}` : part.charAt(0).toUpperCase() + part.slice(1))
        .join(' ');
    }

    function inferSemanticKind(compId, el) {
      const id = String(compId || '');
      const tag = el.tagName.toLowerCase();
      if (tag === 'img' || tag === 'svg') {
        return 'Image';
      }
      if (/root$/.test(id)) {
        return 'Slide';
      }
      if (/title|subtitle|summary|intro|note|kicker|label|caption|text|close/.test(id)) {
        return 'Text';
      }
      if (/image|icon|hero/.test(id)) {
        return 'Image';
      }
      if (/table/.test(id)) {
        return 'Table';
      }
      if (/row/.test(id)) {
        return 'Row';
      }
      if (/chips|pillars|badges/.test(id)) {
        return 'Chips';
      }
      if (/step/.test(id)) {
        return 'Step';
      }
      if (/card|left|right|proof|takeaway|module/.test(id)) {
        return 'Card';
      }
      if (/grid|comparison|main|pipeline|flow|continuity|pev|bottom|top/.test(id)) {
        return 'Group';
      }
      if (/kicker|title|subtitle/.test(id)) {
        return 'Text';
      }
      return tag.toUpperCase();
    }

    function isMeaningfulElement(el, view) {
      if (!(el instanceof view.HTMLElement || el instanceof view.SVGElement)) {
        return false;
      }
      const tag = el.tagName.toLowerCase();
      if (!meaningfulTags.has(tag)) {
        return false;
      }
      const style = view.getComputedStyle(el);
      if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) === 0) {
        return false;
      }
      const rect = el.getBoundingClientRect();
      if (!rect || rect.width < 4 || rect.height < 4) {
        return false;
      }
      const area = rect.width * rect.height;
      if (tag === 'path' || tag === 'line' || tag === 'polyline' || tag === 'polygon') {
        return area > 10 || (rect.width > 8 || rect.height > 8);
      }
      if (tag === 'div' || tag === 'section' || tag === 'article') {
        const hasSignal = el.dataset.compId || el.querySelector('img,svg,h1,h2,h3,p,button,a,code,table,ul,ol');
        return area > 1200 && !!hasSignal;
      }
      if (tag === 'span') {
        return area > 300 && shorten(el.textContent || '', 16).length > 0;
      }
      return area > 80;
    }

    function getActiveSlide(doc, view) {
      const allSlides = [...doc.querySelectorAll('.slidev-page')];
      if (!allSlides.length) {
        return null;
      }
      const exact = allSlides.find((slide) => Number(slide.getAttribute('data-slidev-no')) === state.slideNo);
      if (exact) {
        return exact;
      }
      return allSlides.find((slide) => {
        const rect = slide.getBoundingClientRect();
        const style = view.getComputedStyle(slide);
        return rect.width > 0 && rect.height > 0 && style.display !== 'none' && style.visibility !== 'hidden';
      }) || allSlides[0];
    }

    function intersectRect(rect, bounds) {
      const left = Math.max(rect.left, bounds.left);
      const top = Math.max(rect.top, bounds.top);
      const right = Math.min(rect.right, bounds.right);
      const bottom = Math.min(rect.bottom, bounds.bottom);
      const width = Math.max(0, right - left);
      const height = Math.max(0, bottom - top);
      return { left, top, right, bottom, width, height };
    }

    function collectSemanticTree(rootEl) {
      const view = getIframeWindow();
      const frameRect = deckFrame.getBoundingClientRect();
      const canvasBounds = rootEl.getBoundingClientRect();

      const candidateElements = [];
      if (rootEl.dataset.compId) {
        candidateElements.push(rootEl);
      }
      candidateElements.push(...rootEl.querySelectorAll('[data-comp-id]'));
      if (!candidateElements.length) {
        return [];
      }

      let idCounter = 0;
      const nodeByElement = new Map();
      const nodes = [];

      for (const el of candidateElements) {
        const style = view.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) === 0) {
          continue;
        }
        const rect = el.getBoundingClientRect();
        if (!rect || rect.width < 4 || rect.height < 4) {
          continue;
        }
        const visibleRect = intersectRect(rect, canvasBounds);
        const compId = el.dataset.compId;
        const semanticKind = inferSemanticKind(compId, el);
        const node = {
          id: `comp-${++idCounter}`,
          compId,
          tag: semanticKind,
          domTag: el.tagName.toLowerCase(),
          label: humanizeCompId(compId) || semanticKind,
          text: shorten(el.textContent || el.getAttribute('alt') || '', 80),
          depth: 0,
          selector: cssPath(el),
          rect: visibleRect.width > 0 && visibleRect.height > 0 ? {
            left: frameRect.left + visibleRect.left,
            top: frameRect.top + visibleRect.top,
            width: visibleRect.width,
            height: visibleRect.height,
          } : null,
          localRect: {
            left: rect.left,
            top: rect.top,
            width: rect.width,
            height: rect.height,
          },
          zIndex: Number.parseInt(style.zIndex, 10) || 0,
          layerHint: '0.0',
          classes: [...el.classList].slice(0, 5).join(' '),
          parentId: null,
          children: [],
          virtual: false,
        };
        nodeByElement.set(el, node);
        nodes.push(node);
      }

      for (const [el, node] of nodeByElement.entries()) {
        let parent = el.parentElement ? el.parentElement.closest('[data-comp-id]') : null;
        while (parent && !nodeByElement.has(parent)) {
          parent = parent.parentElement ? parent.parentElement.closest('[data-comp-id]') : null;
        }
        if (parent) {
          node.parentId = nodeByElement.get(parent).id;
        }
      }

      const byId = new Map(nodes.map((node) => [node.id, node]));
      for (const node of nodes) {
        if (node.parentId && byId.has(node.parentId)) {
          byId.get(node.parentId).children.push(node);
        }
      }

      const sortNodes = (items) => items.sort((a, b) => {
        const dy = (a.localRect?.top || 0) - (b.localRect?.top || 0);
        if (Math.abs(dy) > 4) {
          return dy;
        }
        return (a.localRect?.left || 0) - (b.localRect?.left || 0);
      });

      const assignDepth = (node, depth) => {
        node.depth = depth;
        node.layerHint = `${depth}.${node.zIndex}`;
        sortNodes(node.children);
        node.children.forEach((child) => assignDepth(child, depth + 1));
      };

      const roots = nodes.filter((node) => !node.parentId);
      sortNodes(roots);
      roots.forEach((root) => assignDepth(root, 0));
      return roots;
    }

    function collectFallbackTree(rootEl) {
      const view = getIframeWindow();
      const seen = new WeakSet();
      let idCounter = 0;
      const canvasBounds = rootEl.getBoundingClientRect();
      const frameRect = deckFrame.getBoundingClientRect();

      function walk(el, depth) {
        if (seen.has(el)) {
          return null;
        }
        seen.add(el);
        const children = [];
        for (const child of el.children) {
          const childNode = walk(child, depth + 1);
          if (childNode) {
            children.push(childNode);
          }
        }
        if (!isMeaningfulElement(el, view)) {
          if (children.length === 1) {
            return children[0];
          }
          if (children.length > 1) {
            return {
              id: `virtual-${++idCounter}`,
              tag: 'group',
              label: 'Grouped children',
              compId: '',
              text: '',
              depth,
              selector: '',
              rect: null,
              parentId: null,
              children,
              virtual: true,
              zIndex: 0,
              classes: '',
            };
          }
          return null;
        }

        const rect = el.getBoundingClientRect();
        const visibleRect = intersectRect(rect, canvasBounds);
        if (visibleRect.width < 4 || visibleRect.height < 4) {
          return null;
        }
        const style = view.getComputedStyle(el);
        const tag = el.tagName.toLowerCase();
        const label = el.dataset.compId || shorten(el.getAttribute('aria-label') || el.textContent || el.getAttribute('alt') || tag);
        const node = {
          id: `comp-${++idCounter}`,
          compId: el.dataset.compId || '',
          tag,
          domTag: tag,
          label: label || tag,
          text: shorten(el.textContent || el.getAttribute('alt') || '', 80),
          depth,
          selector: cssPath(el),
          rect: {
            left: frameRect.left + visibleRect.left,
            top: frameRect.top + visibleRect.top,
            width: visibleRect.width,
            height: visibleRect.height,
          },
          localRect: {
            left: rect.left,
            top: rect.top,
            width: rect.width,
            height: rect.height,
          },
          zIndex: Number.parseInt(style.zIndex, 10) || 0,
          layerHint: `${depth}.${Number.parseInt(style.zIndex, 10) || 0}`,
          classes: [...el.classList].slice(0, 5).join(' '),
          parentId: null,
          children,
          virtual: false,
        };
        for (const child of children) {
          child.parentId = node.id;
        }
        return node;
      }

      const result = walk(rootEl, 0);
      if (!result) {
        return [];
      }
      return result.virtual ? result.children : [result];
    }

    function flattenTree(nodes, output = []) {
      for (const node of nodes) {
        output.push(node);
        if (node.children?.length) {
          flattenTree(node.children, output);
        }
      }
      return output;
    }

    function renderTree(nodes) {
      if (!nodes.length) {
        treeWrap.innerHTML = '<div class="tree-empty">没有抓到可用组件。检查当前页面是否正常渲染。</div>';
        return;
      }
      const lines = [];
      const walk = (node) => {
        const indent = node.depth * 18;
        const cls = ['tree-item'];
        if (state.activeId === node.id) {
          cls.push('active');
        }
        if (state.selectionIds.includes(node.id)) {
          cls.push('selected');
        }
        lines.push(`
          <div class="${cls.join(' ')}" data-comp-id="${node.id}" style="margin-left:${indent}px">
            <div class="tree-row">
              <input class="tree-check" type="checkbox" data-tree-check="${node.id}" ${state.selectionIds.includes(node.id) ? 'checked' : ''}>
              <span class="tree-tag">${escapeHtml(node.tag)}</span>
              <span class="tree-label">${escapeHtml(node.label)}</span>
            </div>
            <div class="tree-meta">${escapeHtml(node.compId || node.selector || node.domTag || '')}</div>
          </div>
        `);
        for (const child of node.children || []) {
          walk(child);
        }
      };
      nodes.forEach(walk);
      treeWrap.innerHTML = lines.join('');
    }

    function updatePayload() {
      const selectedComponents = state.selectionIds
        .map((id) => state.componentMap.get(id))
        .filter(Boolean)
        .map((item) => ({
          id: item.id,
          tag: item.tag,
          label: item.label,
          selector: item.selector,
          layer: item.layerHint,
          box: item.localRect,
        }));

      const payload = {
        deck: state.deckName,
        slide: state.slideNo,
        focus: state.activeId ? (() => {
          const node = state.componentMap.get(state.activeId);
          return node ? {
            id: node.id,
            tag: node.tag,
            label: node.label,
            selector: node.selector,
            layer: node.layerHint,
            box: node.localRect,
          } : null;
        })() : null,
        selection_box: null,
        selected_components: selectedComponents,
        human_instruction: state.humanInstruction.trim(),
      };
      state.payloadText = JSON.stringify(payload, null, 2);
    }

    function renderSelectionList() {
      if (!state.selectionIds.length) {
        selectionList.innerHTML = '<div class="empty-state">点击左侧组件树后会出现已选组件列表。</div>';
        selectionCount.textContent = '0';
        updatePayload();
        return;
      }
      const items = state.selectionIds
        .map((id) => state.componentMap.get(id))
        .filter(Boolean)
        .sort((a, b) => a.depth - b.depth || b.zIndex - a.zIndex)
        .map((item) => `
          <div class="selected-item">
            <div class="selected-item-head">
              <strong>${escapeHtml(item.tag)} · ${escapeHtml(item.label)}</strong>
              <button type="button" data-remove-id="${item.id}">移除</button>
            </div>
            <code>${escapeHtml(item.compId || item.selector || '(no selector)')}</code>
          </div>
        `);
      selectionList.innerHTML = items.join('');
      selectionCount.textContent = String(state.selectionIds.length);
      updatePayload();
    }

    function ensureIframeHighlightStyles(doc) {
      if (!doc || doc.getElementById('codex-component-highlight-style')) {
        return;
      }
      const style = doc.createElement('style');
      style.id = 'codex-component-highlight-style';
      style.textContent = `
        .codex-comp-selected {
          outline: 3px solid rgba(36, 95, 115, 0.95) !important;
          outline-offset: 2px !important;
          box-shadow: 0 0 0 9999px rgba(36, 95, 115, 0.08) !important;
        }
        .codex-comp-active {
          outline: 4px solid rgba(162, 77, 47, 0.98) !important;
          outline-offset: 2px !important;
          box-shadow: 0 0 0 9999px rgba(162, 77, 47, 0.10) !important;
        }
      `;
      doc.head.appendChild(style);
    }

    function findIframeElement(node) {
      const doc = getIframeDocument();
      if (!doc || !node) {
        return null;
      }
      if (node.compId) {
        const exact = doc.querySelector(`[data-comp-id="${escapeCssValue(node.compId)}"]`);
        if (exact) {
          return exact;
        }
      }
      if (node.selector) {
        try {
          return doc.querySelector(node.selector);
        } catch (error) {
          console.warn('Bad selector for component', node.selector, error);
        }
      }
      return null;
    }

    function syncIframeHighlights() {
      const doc = getIframeDocument();
      if (!doc) {
        return;
      }
      ensureIframeHighlightStyles(doc);
      doc.querySelectorAll('.codex-comp-selected').forEach((el) => el.classList.remove('codex-comp-selected'));
      doc.querySelectorAll('.codex-comp-active').forEach((el) => el.classList.remove('codex-comp-active'));

      for (const id of state.selectionIds) {
        const node = state.componentMap.get(id);
        const el = findIframeElement(node);
        if (el) {
          el.classList.add('codex-comp-selected');
        }
      }

      if (state.activeId) {
        const node = state.componentMap.get(state.activeId);
        const el = findIframeElement(node);
        if (el) {
          el.classList.remove('codex-comp-selected');
          el.classList.add('codex-comp-active');
        }
      }
    }

    function syncSelectionUI() {
      renderTree(buildNestedTree());
      syncIframeHighlights();
      renderSelectionList();
      updatePayload();
    }

    function appendTerminalOutput(text) {
      if (!text) {
        return;
      }
      terminalOutput.textContent += text;
      terminalOutput.scrollTop = terminalOutput.scrollHeight;
    }

    function setTerminalStatus(text) {
      terminalStatus.textContent = text;
    }

    async function startTerminal() {
      const fallbackWorkspace = state.profileData.workspaces[0]?.path || '.';
      const cwd = sourceInput.value.trim()
        ? sourceInput.value.trim().split('/').slice(0, -1).join('/') || fallbackWorkspace
        : fallbackWorkspace;
      const res = await fetch('/api/terminal/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ cwd }),
      });
      const data = await res.json();
      if (!res.ok) {
        setTerminalStatus('error');
        terminalOutput.textContent = data.error || '终端启动失败';
        return;
      }
      state.terminalSessionId = data.session_id;
      setBackend('shell');
      terminalOutput.textContent = data.output || '';
      setTerminalStatus(data.alive ? 'shell: connected' : 'shell: stopped');
      if (state.terminalPollTimer) {
        clearInterval(state.terminalPollTimer);
      }
      state.terminalPollTimer = window.setInterval(pollTerminal, 1200);
    }

    async function pollTerminal() {
      if (!state.terminalSessionId) {
        return;
      }
      const res = await fetch(`/api/terminal/read?session_id=${encodeURIComponent(state.terminalSessionId)}`);
      const data = await res.json();
      if (!res.ok) {
        setTerminalStatus('error');
        return;
      }
      appendTerminalOutput(data.output || '');
      setTerminalStatus(data.alive ? 'shell: connected' : 'shell: stopped');
    }

    async function sendTerminal() {
      if (!state.terminalSessionId) {
        return;
      }
      const command = terminalInput.value;
      if (!command.trim()) {
        return;
      }
      const res = await fetch('/api/terminal/write', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: state.terminalSessionId, text: command + '\\n' }),
      });
      const data = await res.json();
      if (!res.ok) {
        setTerminalStatus('error');
        appendTerminalOutput(`\\n[send failed] ${data.error || 'unknown error'}\\n`);
        return;
      }
      terminalInput.value = '';
      appendTerminalOutput(data.output || '');
      setTerminalStatus(data.alive ? 'shell: connected' : 'shell: stopped');
      await pollTerminal();
    }

    async function restartTerminal() {
      if (state.terminalSessionId) {
        await fetch('/api/terminal/stop', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ session_id: state.terminalSessionId }),
        });
      }
      state.terminalSessionId = null;
      terminalOutput.textContent = '正在连接终端…\\n';
      await startTerminal();
    }

    function injectSelectionContext() {
      const context = [
        '# Slidev local edit context',
        state.payloadText || '{}',
        '',
      ].join('\\n');
      terminalInput.value = terminalInput.value
        ? `${terminalInput.value.trimEnd()}\\n\\n${context}`
        : context;
      terminalInput.focus();
    }

    function fillTerminalCommand(command, autoSend = false) {
      terminalInput.value = command;
      terminalInput.focus();
      if (autoSend) {
        sendTerminal();
      }
    }

    function startLocalCodex() {
      fillTerminalCommand(state.quickCommands.codex, true);
    }

    function startLocalClaude() {
      fillTerminalCommand(state.quickCommands.claude, true);
    }

    function runSavedCommand() {
      const command = commandProfileSelect.value.trim();
      if (!command) {
        commandProfileSelect.focus();
        return;
      }
      fillTerminalCommand(command, true);
    }

    function connectSavedSsh() {
      const target = sshProfileSelect.value.trim();
      if (!target) {
        sshProfileSelect.focus();
        return;
      }
      const template = state.quickCommands.sshTemplate;
      fillTerminalCommand(template.replace('{target}', target), true);
    }

    function connectSshTarget() {
      const target = sshTargetInput.value.trim();
      if (!target) {
        sshTargetInput.focus();
        return;
      }
      const template = state.quickCommands.sshTemplate;
      fillTerminalCommand(template.replace('{target}', target), true);
    }

    async function openWorkspace() {
      const path = workspaceSelect.value.trim();
      if (!path) {
        workspaceSelect.focus();
        return;
      }
      if (state.terminalSessionId) {
        const res = await fetch('/api/terminal/write', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            session_id: state.terminalSessionId,
            text: `cd ${JSON.stringify(path)}\\n`,
          }),
        });
        const data = await res.json();
        if (res.ok) {
          appendTerminalOutput(data.output || '');
          await pollTerminal();
        }
      }
    }

    function selectOnly(componentId) {
      state.activeId = componentId;
      state.selectionIds = [componentId];
      syncSelectionUI();
    }

    function toggleSelection(componentId) {
      state.activeId = componentId;
      if (state.selectionIds.includes(componentId)) {
        state.selectionIds = state.selectionIds.filter((id) => id !== componentId);
      } else {
        state.selectionIds = [...state.selectionIds, componentId];
      }
      syncSelectionUI();
    }

    function buildNestedTree() {
      const roots = state.components.filter((item) => !item.parentId);
      const byId = new Map(state.components.map((item) => [item.id, { ...item, children: [] }]));
      for (const item of state.components) {
        if (item.parentId && byId.has(item.parentId)) {
          byId.get(item.parentId).children.push(byId.get(item.id));
        }
      }
      return roots.map((root) => byId.get(root.id));
    }

    async function inspectCurrentSlide() {
      const doc = getIframeDocument();
      const view = getIframeWindow();
      if (!doc || !view) {
        setStatus('iframe 尚未就绪', 'danger');
        return;
      }

      // Some overfull slides keep scroll state inside the iframe; reset before sampling boxes.
      doc.documentElement.scrollTop = 0;
      doc.documentElement.scrollLeft = 0;
      if (doc.body) {
        doc.body.scrollTop = 0;
        doc.body.scrollLeft = 0;
      }
      view.scrollTo(0, 0);

      let activeSlide = null;
      for (let attempt = 0; attempt < 20; attempt += 1) {
        activeSlide = getActiveSlide(doc, view);
        if (activeSlide) {
          break;
        }
        await new Promise((resolve) => setTimeout(resolve, 150));
      }

      if (!activeSlide) {
        setStatus('未找到 Slidev 页面，请检查构建结果', 'danger');
        return;
      }

      const semanticNested = collectSemanticTree(activeSlide);
      const nested = semanticNested.length ? semanticNested : collectFallbackTree(activeSlide);
      state.components = flattenTree(nested, []);
      state.componentMap = new Map(state.components.map((item) => [item.id, item]));
      state.activeId = state.components[0]?.id || null;
      state.selectionIds = state.activeId ? [state.activeId] : [];
      syncSelectionUI();
      setStatus(`第 ${state.slideNo} 页已解析，共 ${state.components.length} 个组件`, 'success');
    }

    document.getElementById('buildBtn').addEventListener('click', buildDeck);
    document.getElementById('loadSlideBtn').addEventListener('click', openSlide);
    prevSlideBtn.addEventListener('click', () => shiftSlide(-1));
    nextSlideBtn.addEventListener('click', () => shiftSlide(1));
    document.getElementById('refreshTreeBtn').addEventListener('click', inspectCurrentSlide);
    instructionBox.addEventListener('input', () => {
      state.humanInstruction = instructionBox.value;
      updatePayload();
    });
    document.getElementById('injectContextBtn').addEventListener('click', injectSelectionContext);
    document.getElementById('restartTerminalBtn').addEventListener('click', restartTerminal);
    document.getElementById('sendTerminalBtn').addEventListener('click', sendTerminal);
    document.getElementById('startCodexBtn').addEventListener('click', startLocalCodex);
    document.getElementById('startClaudeBtn').addEventListener('click', startLocalClaude);
    document.getElementById('openWorkspaceBtn').addEventListener('click', openWorkspace);
    document.getElementById('runCommandProfileBtn').addEventListener('click', runSavedCommand);
    document.getElementById('connectSshProfileBtn').addEventListener('click', connectSavedSsh);
    document.getElementById('connectSshBtn').addEventListener('click', connectSshTarget);
    terminalInput.addEventListener('keydown', (event) => {
      if ((event.metaKey || event.ctrlKey) && event.key === 'Enter') {
        event.preventDefault();
        sendTerminal();
      }
    });
    treeWrap.addEventListener('click', (event) => {
      const removeBtn = event.target.closest('[data-remove-id]');
      if (removeBtn) {
        const componentId = removeBtn.dataset.removeId;
        state.selectionIds = state.selectionIds.filter((id) => id !== componentId);
        if (state.activeId === componentId) {
          state.activeId = state.selectionIds[0] || null;
        }
        syncSelectionUI();
        return;
      }
      const check = event.target.closest('[data-tree-check]');
      if (check) {
        toggleSelection(check.dataset.treeCheck);
        return;
      }
      const target = event.target.closest('[data-comp-id]');
      if (!target) {
        return;
      }
      selectOnly(target.dataset.compId);
    });
    sourceSelect.addEventListener('change', () => {
      if (sourceSelect.value) {
        sourceInput.value = sourceSelect.value;
      }
    });
    deckFrame.addEventListener('load', () => {
      setTimeout(inspectCurrentSlide, 500);
    });
    window.addEventListener('keydown', (event) => {
      if (event.target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(event.target.tagName)) {
        return;
      }
      if (event.key === 'ArrowLeft') {
        event.preventDefault();
        shiftSlide(-1);
      } else if (event.key === 'ArrowRight') {
        event.preventDefault();
        shiftSlide(1);
      } else if (event.key.toLowerCase() === 'r') {
        event.preventDefault();
        inspectCurrentSlide();
      }
    });

    Promise.all([
      loadSources(),
      loadTerminalPresets(),
      loadProfiles(),
    ])
      .then(() => startTerminal())
      .catch((error) => {
        console.error(error);
        setStatus('初始化页面失败', 'danger');
        setTerminalStatus('error');
        terminalOutput.textContent = String(error);
      });
    updatePayload();
  </script>
</body>
</html>
"""


def json_response(handler: BaseHTTPRequestHandler, payload: dict, status: int = 200) -> None:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)


def safe_slug(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-")
    return value or "deck"


def build_name_for(slide_path: Path) -> str:
    stat = slide_path.stat()
    digest = hashlib.sha1(f"{slide_path}:{stat.st_mtime_ns}:{stat.st_size}".encode("utf-8")).hexdigest()[:10]
    return f"{safe_slug(slide_path.stem)}-{digest}"


def stage_slide_source(slide_path: Path, deck_name: str) -> Path:
    """Make an external slide deck buildable inside the Slidev workspace."""
    try:
        slide_path.resolve().relative_to(SLIDEV_ROOT.resolve())
        return slide_path
    except ValueError:
        pass

    stage_dir = STAGE_ROOT / deck_name
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)

    source_dir = slide_path.parent.resolve()
    source_link = stage_dir / "_src"
    source_link.symlink_to(source_dir, target_is_directory=True)

    css_files = sorted(source_dir.glob("*.css"))
    for css_file in css_files:
        target = stage_dir / css_file.name
        if target.exists() or target.is_symlink():
            target.unlink()
        target.symlink_to(css_file)

    content = slide_path.read_text(encoding="utf-8")

    # Rewrite local relative asset refs so external decks can keep sibling assets.
    rewritten = re.sub(r'(["\'(])\./', r"\1./_src/", content)
    staged_slide = stage_dir / slide_path.name
    staged_slide.write_text(rewritten, encoding="utf-8")
    return staged_slide


def list_sources() -> list[dict]:
    seen: set[str] = set()
    items: list[dict] = []
    for root in SOURCE_ROOTS:
        if not root.exists():
            continue
        for path in root.rglob("*.md"):
            if path.name.startswith("."):
                continue
            if "node_modules" in path.parts or ".git" in path.parts:
                continue
            key = str(path.resolve())
            if key in seen:
                continue
            seen.add(key)
            label = f"{path.name} · {path.parent}"
            name = path.name.lower()
            score = 100
            full = str(path).lower()
            if "visual-editor-demo" in full:
                score = 0
            elif "researchos-review-slides" in name:
                score = 0
            elif "slide" in name or "slides" in name:
                score = 10
            elif "review" in name:
                score = 20
            elif path.parent.name == "output":
                score = 40
            items.append({"path": key, "label": label, "score": score})
            if len(items) >= SOURCE_LIMIT:
                break
    items.sort(key=lambda item: (item["score"], item["label"]))
    return [{"path": item["path"], "label": item["label"]} for item in items]


def load_profile_config() -> dict:
    defaults = {
        "workspaces": [
            {"label": "slidev-maker", "path": str(SLIDEV_ROOT)},
            {"label": "visual-editor-demo", "path": str((SLIDEV_ROOT / "examples" / "visual-editor-demo").resolve())},
        ],
        "commands": [
            {"label": "Local Codex", "command": LOCAL_CODEX_COMMAND},
            {"label": "Local Claude", "command": LOCAL_CLAUDE_COMMAND},
        ],
        "ssh_targets": [],
    }
    if not PROFILE_PATH.exists():
        return defaults
    try:
        data = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return defaults
    result = {}
    for key, fallback in defaults.items():
        value = data.get(key, fallback)
        result[key] = value if isinstance(value, list) else fallback
    return result


def build_slidev(slide_path: Path) -> tuple[str, str]:
    deck_name = build_name_for(slide_path)
    out_dir = CACHE_ROOT / deck_name
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    STAGE_ROOT.mkdir(parents=True, exist_ok=True)
    build_source = stage_slide_source(slide_path, deck_name)
    cmd = [
        NPX_BIN,
        "slidev",
        "build",
        str(build_source),
        "--base",
        f"/workspace/{deck_name}/",
        "--out",
        str(out_dir),
    ]
    proc = subprocess.run(
        cmd,
        cwd=SLIDEV_ROOT,
        capture_output=True,
        text=True,
        timeout=240,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or "Slidev build failed")
    return deck_name, proc.stdout


def guess_type(path: Path) -> str:
    mime, _ = mimetypes.guess_type(str(path))
    return mime or "application/octet-stream"


def read_terminal_session(session: dict, limit: int = 65536) -> str:
    chunks: list[bytes] = []
    remaining = limit
    master_fd = session["master_fd"]
    while remaining > 0:
        try:
            data = os.read(master_fd, min(4096, remaining))
        except BlockingIOError:
            break
        except OSError:
            break
        if not data:
            break
        chunks.append(data)
        remaining -= len(data)
    text = b"".join(chunks).decode("utf-8", errors="replace")
    return ANSI_RE.sub("", text)


def start_terminal_session(cwd: Path) -> tuple[str, str]:
    master_fd, slave_fd = pty.openpty()
    env = os.environ.copy()
    env.setdefault("TERM", "xterm-256color")
    proc = subprocess.Popen(
        SHELL_COMMAND,
        cwd=str(cwd),
        stdin=slave_fd,
        stdout=slave_fd,
        stderr=slave_fd,
        env=env,
        start_new_session=True,
        close_fds=True,
    )
    os.close(slave_fd)
    os.set_blocking(master_fd, False)
    session_id = uuid.uuid4().hex[:12]
    session = {
        "id": session_id,
        "proc": proc,
        "master_fd": master_fd,
        "cwd": str(cwd),
    }
    with TERMINAL_LOCK:
        TERMINAL_SESSIONS[session_id] = session
    return session_id, read_terminal_session(session)


def get_terminal_session(session_id: str) -> dict | None:
    with TERMINAL_LOCK:
        return TERMINAL_SESSIONS.get(session_id)


def stop_terminal_session(session_id: str) -> None:
    with TERMINAL_LOCK:
        session = TERMINAL_SESSIONS.pop(session_id, None)
    if not session:
        return
    proc = session["proc"]
    try:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=2)
    except Exception:  # noqa: BLE001
        try:
            proc.kill()
        except Exception:  # noqa: BLE001
            pass
    try:
        os.close(session["master_fd"])
    except OSError:
        pass


class SlidevReviewHandler(BaseHTTPRequestHandler):
    server_version = "SlidevReview/0.1"

    def do_HEAD(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            data = INDEX_HTML.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            return

        if parsed.path == "/api/sources":
            data = json.dumps({"sources": list_sources()}, ensure_ascii=False).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            return

        if parsed.path == "/api/terminal/presets":
            data = json.dumps(
                {
                    "codex": LOCAL_CODEX_COMMAND,
                    "claude": LOCAL_CLAUDE_COMMAND,
                    "ssh_template": SSH_TEMPLATE,
                },
                ensure_ascii=False,
            ).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            return

        if parsed.path == "/api/terminal/profiles":
            data = json.dumps(load_profile_config(), ensure_ascii=False).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            return

        if parsed.path.startswith("/workspace/"):
            self.serve_workspace(parsed.path, head_only=True)
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            data = INDEX_HTML.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if parsed.path == "/api/sources":
            json_response(self, {"sources": list_sources()})
            return

        if parsed.path == "/api/terminal/presets":
            json_response(
                self,
                {
                    "codex": LOCAL_CODEX_COMMAND,
                    "claude": LOCAL_CLAUDE_COMMAND,
                    "ssh_template": SSH_TEMPLATE,
                },
            )
            return

        if parsed.path == "/api/terminal/profiles":
            json_response(self, load_profile_config())
            return

        if parsed.path == "/api/terminal/read":
            query = parse_qs(parsed.query)
            session_id = query.get("session_id", [""])[0]
            session = get_terminal_session(session_id)
            if not session:
                json_response(self, {"error": "Terminal session not found"}, status=404)
                return
            proc = session["proc"]
            json_response(
                self,
                {
                    "session_id": session_id,
                    "output": read_terminal_session(session),
                    "alive": proc.poll() is None,
                },
            )
            return

        if parsed.path.startswith("/workspace/"):
            self.serve_workspace(parsed.path, head_only=False)
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length or 0)
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            json_response(self, {"error": "Invalid JSON body"}, status=400)
            return

        if parsed.path == "/api/terminal/start":
            cwd_value = payload.get("cwd") or str(SLIDEV_ROOT)
            cwd = Path(cwd_value).expanduser()
            if not cwd.exists() or not cwd.is_dir():
                json_response(self, {"error": f"Invalid cwd: {cwd}"}, status=400)
                return
            session_id, output = start_terminal_session(cwd.resolve())
            session = get_terminal_session(session_id)
            json_response(
                self,
                {
                    "session_id": session_id,
                    "output": output,
                    "alive": bool(session and session["proc"].poll() is None),
                },
            )
            return

        if parsed.path == "/api/terminal/write":
            session_id = payload.get("session_id", "")
            text = payload.get("text", "")
            session = get_terminal_session(session_id)
            if not session:
                json_response(self, {"error": "Terminal session not found"}, status=404)
                return
            try:
                os.write(session["master_fd"], text.encode("utf-8"))
            except OSError as exc:
                json_response(self, {"error": str(exc)}, status=500)
                return
            proc = session["proc"]
            json_response(
                self,
                {
                    "session_id": session_id,
                    "output": read_terminal_session(session),
                    "alive": proc.poll() is None,
                },
            )
            return

        if parsed.path == "/api/terminal/stop":
            session_id = payload.get("session_id", "")
            stop_terminal_session(session_id)
            json_response(self, {"ok": True})
            return

        if parsed.path != "/api/build":
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")
            return

        slide_path = payload.get("slide_path", "")
        if not slide_path:
            json_response(self, {"error": "slide_path is required"}, status=400)
            return

        path = Path(slide_path).expanduser()
        if not path.exists() or not path.is_file():
            json_response(self, {"error": f"File not found: {path}"}, status=404)
            return
        if path.suffix.lower() != ".md":
            json_response(self, {"error": "Only Slidev markdown files are supported in this prototype"}, status=400)
            return

        try:
            deck_name, stdout = build_slidev(path.resolve())
        except Exception as exc:  # noqa: BLE001
            json_response(self, {"error": str(exc)}, status=500)
            return

        json_response(
            self,
            {
                "deck_name": deck_name,
                "deck_base": f"/workspace/{deck_name}",
                "stdout": stdout[-1200:],
            },
        )

    def serve_workspace(self, request_path: str, head_only: bool = False) -> None:
        rel = request_path.removeprefix("/workspace/")
        parts = [part for part in rel.split("/") if part]
        if not parts:
            self.send_error(HTTPStatus.NOT_FOUND, "Missing workspace name")
            return
        deck_name = parts[0]
        deck_root = CACHE_ROOT / deck_name
        if not deck_root.exists():
            self.send_error(HTTPStatus.NOT_FOUND, "Deck not found")
            return

        subparts = parts[1:]
        if not subparts:
            target = deck_root / "index.html"
        else:
            candidate = deck_root.joinpath(*subparts)
            target = candidate if candidate.is_file() else deck_root / "index.html"

        if not target.exists():
            self.send_error(HTTPStatus.NOT_FOUND, "Asset not found")
            return

        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", guess_type(target))
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if not head_only:
            self.wfile.write(data)


def main() -> None:
    CACHE_ROOT.mkdir(parents=True, exist_ok=True)
    httpd = ThreadingHTTPServer((HOST, PORT), SlidevReviewHandler)
    print(f"Slidev review service running on http://{HOST}:{PORT}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
