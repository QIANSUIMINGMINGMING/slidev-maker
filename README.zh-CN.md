# slidev-maker

**面向 [Slidev](https://sli.dev) 的 Vibe Slide Making 工具**。

它不是只会生成 deck，而是把“看幻灯片、选组件、写修改要求、继续在终端里工作”放到同一个页面里。

English version: [README.md](./README.md)

## 为什么做这个

现在大多数做幻灯片的流程，还是被拆成两半：

- 浏览器里看页面
- 终端或 Agent 工具里改页面

`slidev-maker` 想把这两个工作面重新合并：

- 中间是实时渲染的 Slidev 页面
- 左侧是语义组件树
- 右侧是工作终端、本地 Agent 启动入口、工作区切换和 SSH 目标

这就是我们想强调的 `Vibe Slide Making`：
让做 slide 的过程保持连续，不要频繁切应用。

## 项目包含什么

- `CLI 生成器`：从主题、提纲、JSON/YAML 自动生成 Slidev deck
- `可视编辑器`：把渲染后的 Slidev 页面当成“语义组件树”，而不是一堆原始 DOM
- `真实高亮`：选中组件时，直接高亮真实 Slidev 元素，而不是再画一个假的框
- `工作终端`：页面右侧保持一个 shell，再从这个 shell 里一键进入本地 `codex`、本地 `claude` 或 `ssh`
- `本地优先部署`：默认支持 `127.0.0.1` 本地使用，也支持 `0.0.0.0` + 反向代理

## 核心宣传点

`Vibe Slide Making` 是这个项目最应该被记住的一句话：

- 直接看真实 slide
- 直接选中语义组件
- 直接写局部修改要求
- 直接在同页终端里继续跑 codex / claude / ssh

不再浏览器和终端来回横跳。

## 截图

![Slidev Visual Editor 总览](./docs/assets/visual-editor-overview-full.png)

## 快速开始

```bash
git clone https://github.com/QIANSUIMINGMINGMING/slidev-maker.git
cd slidev-maker
npm install
npm run build
```

本地启动可视编辑器：

```bash
npm run review:local
# 或
./review-service/run-local.sh
```

浏览器打开：

```text
http://127.0.0.1:8611/
```

可直接用仓库内置 demo deck：

```text
examples/visual-editor-demo/slides.md
```

## 可视编辑器工作流

1. 从本地 `slides.md` 构建一个 Slidev 页面
2. 在左侧语义树中浏览组件
3. 点击一行：单选并聚焦组件
4. 勾选复选框：构造多选组件集合
5. 在右侧填写修改要求
6. 把当前选择上下文注入终端
7. 在同一个页面里的 shell 中继续工作，不再切去独立终端应用

## GitHub 状态

当前远端仓库：

```text
https://github.com/QIANSUIMINGMINGMING/slidev-maker
```

截至 2026 年 3 月 16 日：

- `origin/main` 已存在且可访问
- 远端目前还是最初公开版本
- 这次新增的可视编辑器、内置 shell、profiles、截图和中英文文档都还在本地，尚未 push

### 工作终端

可视编辑器始终保持一个内置 shell。你可以直接在这个 shell 里：

- 启动本地 `codex`
- 启动本地 `claude`
- 用 `ssh` 连接远端机器
- 一键切换到保存好的工作区

说明：

- 浏览器页面不是在模拟一个完整 Agent IDE
- 这个设计的重点，是把“看 Slide + 选组件 + 写请求 + 跑终端”合到一个页面里
- 因为当前还不是完整终端模拟器，复杂 TUI 在浏览器中的显示可能仍不完美

### 保存的 Profiles

你可以把自己的工作区、启动命令、SSH 目标放到：

```text
review-service/profiles.json
```

可以从这个模板开始：

```text
review-service/profiles.example.json
```

格式如下：

```json
{
  "workspaces": [{ "label": "my-project", "path": "/abs/path/to/project" }],
  "commands": [{ "label": "Local Codex", "command": "codex --no-alt-screen" }],
  "ssh_targets": [{ "label": "gpu01", "target": "user@gpu01" }]
}
```

### 可配置快捷命令

不改代码就能替换 shell 和快捷命令：

```bash
export SLIDEV_EDITOR_CODEX_CMD='codex --no-alt-screen'
export SLIDEV_EDITOR_CLAUDE_CMD='claude'
export SLIDEV_EDITOR_SHELL_CMD='/bin/bash -i'
export SLIDEV_EDITOR_SSH_TEMPLATE='ssh {target}'
export SLIDEV_EDITOR_PROFILE_PATH='/abs/path/to/profiles.json'
```

## 本地 / 公网部署

只绑定本机：

```bash
npm run review:local
```

绑定全部网卡：

```bash
npm run review:public
# 或
./review-service/run-public.sh
```

服务支持 `HOST` 和 `PORT`：

```bash
HOST=127.0.0.1 PORT=8612 python3 review-service/server.py
```

## CLI 生成器

按主题生成：

```bash
node dist/index.js generate --topic "Kubernetes Architecture" --time 20m --theme seriph
```

按提纲生成：

```bash
node dist/index.js generate --input examples/sample-outline.txt
```

预览：

```bash
npx slidev output/slides.md
```

导出：

```bash
npx slidev export output/slides.md --format pdf --output presentation.pdf
npx slidev export output/slides.md --format png --output slides-png
```

## 示例

- [examples/visual-editor-demo/slides.md](./examples/visual-editor-demo/slides.md)：可视编辑器最小 demo
- [examples/paper-to-slides/README.md](./examples/paper-to-slides/README.md)：论文转 Slide deck 示例
- [examples/sample-outline.txt](./examples/sample-outline.txt)：提纲输入示例
- [examples/sample-slides.json](./examples/sample-slides.json)：结构化输入示例

## 仓库结构

```text
src/                      CLI 生成器
review-service/           语义可视编辑器 + 内置 shell 服务
examples/                 demo deck 和输入样例
templates/                默认生成模板
skills/                   Agent/Skill 集成提示
docs/assets/              文档截图
```

## Roadmap

- 更强的语义分组能力，尤其是 SVG / 图表场景
- 用原生终端渲染替代当前纯文本 PTY 展示
- 从选中组件直接回写 `slides.md`
- 演示站点与短视频介绍

## License

MIT
