# UI evidence · 界面截图怎么交付

[Start](../README.md) · [中文首页](zh-CN.md) · [Task guide](routing.md) · [Agent instructions](../skills/contribution-writing/references/verification-evidence.md)

Follow the repository's UI verification and screenshot rules. A rule still applies even if it leaves the placement of images open. For a new visible PR or MR draft with no applicable rules, include a matched pair like the one below in the body or a comment draft. Keep replacements in place.

界面改动先看仓库规范。即使仓库只写了“请附截图”，也按这条要求处理，无需额外发评论。新起草可视改动的 PR 或 MR 时，若确认没有规定，主动准备下面这样的前后图。正文或评论稿选一处，换图沿用原位置。

Respect text-only requests. If rules are inaccessible, report the gap. For a draft, keep the images private and separate from the text. Upload and post only when authorized. If screenshots are unavailable, explain the gap and give a manual check.

只要文字时按要求交付。查不到规范时说明限制。起草时把本地图片和可复制的文字分开，获得授权后再上传、发布。暂时无法截图时，说明原因和手动验证方法。

## Before and after · 前后对照示例

**Reading list at 390 × 520** · Chromium · synthetic data

Open the list and tap **Save** on the second book. The title used to push the button out of reach. It now truncates and leaves the button visible.

| Before · 修改前 | After · 修改后 |
| --- | --- |
| ![The long title clips the second Save button](assets/before.png) | ![The clipped title leaves Save visible on the second card](assets/after.png) |

The browser checked the tap target at the button's center, then clicked it on the updated page and verified **Saved**. The example uses local state. No server or persistence was tested.

打开阅读列表，点击第二本书的“保存”。原先长标题挤掉了按钮，修复后标题会省略。两张图使用同一浏览器、数据和视口。浏览器还核对了按钮中心点能否点中，以及点击后的状态。这个示例只覆盖本地交互。

## Reproduce locally

These are captures from the [example page](../evals/fixtures/ui/index.html). The [browser check](../evals/fixtures/ui/check-ui.cjs) renders the Git versions directly. The screenshots in this document use relative links to images already in this documentation. A real PR or comment needs attachments or reachable image URLs.

From the clone root, create a fresh project with Git, Python 3.10+ and a POSIX shell.

```sh
sample=$(python3 evals/scenario.py ui-comment)
cd "$sample"
```

The disposable project has no dependencies installed. Use Node.js and make Playwright resolvable in that project, for example with `npm install --no-save --package-lock=false playwright` and `npx playwright install chromium` there. You can also use an existing compatible installation and set `BROWSER_EXECUTABLE` to an available browser. Run the check in this fresh directory. A failed check may leave partial images.

```sh
mkdir evidence &&
  node check-ui.cjs > evidence/run.log &&
  mv evidence/run.log evidence/check.txt &&
  cat evidence/check.txt
```

Open `evidence/before.png` and `evidence/after.png`. Inspect the exact revisions in `evidence/check.txt`.

此示例仓库没有 UI 验收要求。更换仓库时，先查目标仓库的规范。不同规则下的对照测试见[评测指南](evaluation.md#short-developer-requests)。
