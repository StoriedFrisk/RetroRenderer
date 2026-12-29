# 地灵殿的书架 · RetroRenderer 0.2.1

从 Hexo / Butterfly 的已生成网页制作 3DS 与 Wii U 用的静态阅读站。日常仍按原来的方式发布博客。兼容站放在独立仓库，电脑和 NAS 关机后也能访问。这里只包含渲染工具，不包含 Hexo 源码或任何登录信息。

## Old 3DS 修复版 0.2.1

本次仅在原版静态站通过检查后追加一次转换。保留原有入口和阅读页码。3DS 的正文、文章卡片和封面按原宽度重新编码为非渐进 JPEG，每片最多 320 × 240 像素、23,000 字节。默认把图片放进 HTML，分图版使用独立文件。原首页横幅和头像沿用旧版加载方式，卡片有额外文字链接。Wii U 的文件不变。

### 从已有 0.2 仓库升级

将 compat.py、rebuild.ps1、README.md 与 .github/workflows/retro.yml 复制到原来的 RetroRenderer 仓库并保留相对目录。若已自定义工作流，只需在 python check.py compiled upstream 通过后增加一行同样缩进的 python compat.py compiled。不要重新运行 git init。

```powershell
git add compat.py rebuild.ps1 README.md .github/workflows/retro.yml
git diff --cached --stat
git commit -m "Add embedded and external JPEG readers for Old 3DS"
git push
```

Actions → Build RetroRenderer → Run workflow → main → 勾选 publish。若直接托管静态文件，使用新版静态站包整体替换原发布内容。对手工构建的全新 0.2 输出，可以在 check.py 之后运行一次 compat.py，勿重复转换。转换后会自动检查两种模式的图片字节和链接，旧 check.py 只适用于转换前。

### 测试

访问 /RetroRenderer/3ds/probe.html。A 为外部图片，B 为相同内容的内嵌图片，C 单独打开该 JPEG。只有 B 显示就使用默认模式。只有 A 显示就点“换分图”，也可以直接收藏 /RetroRenderer/3ds/eindex.html。若 A 与 B 都正常但文章仍异常，请记录 C 的结果及出错文章页码。若没有测图按钮，先查看 Actions 是否部署成功并刷新缓存。

## 建议部署方式

### 1. 准备独立仓库

登录 StoriedFrisk，在 [GitHub 新建仓库](https://github.com/new)，仓库名填 **RetroRenderer**，选 Public，不初始化 README、License 或 .gitignore。原博客仓库的 Pages 设置保持原样。

把工具包解压到 H 盘的新文件夹。以下示例假设能直接看到 `H:\RetroRenderer\build.py` 和 `H:\RetroRenderer\.github\workflows\retro.yml`。如果有旧版，先保留旧目录，再解压新版。不要在 H 盘根目录或 Hexo 目录运行 Git 初始化。Windows 安装 Git 后，在 PowerShell 依次执行以下命令，任一条报错先停止。

```powershell
Set-Location 'H:\RetroRenderer'
Get-Item .\build.py, .\.github\workflows\retro.yml
git init -b main
git add .github/workflows/retro.yml .gitignore README.md build.py catalog.py render.py check.py compat.py test_renderer.py extras.js reader.css requirements.txt rebuild.ps1
git status --short
git commit -m "Build RetroRenderer 0.2.1 for 3DS and Wii U"
git remote add origin https://github.com/StoriedFrisk/RetroRenderer.git
git push -u origin main
```

提交前应只看到上述工具文件。首次推送按提示在浏览器授权 Git。若提示 author identity unknown，请先在这个仓库配置自己的 git user.name 和 user.email，再重试 commit。若远端已有提交，先克隆已有仓库，再拷入工具文件，不要强推。

### 2. 先检查，再发布

1. 在新仓库打开 **Settings → Pages → Build and deployment → Source → GitHub Actions**。无需另建 GitHub 提供的静态站模板。
2. 进入 **Actions → Build RetroRenderer → Run workflow**。选 main，第一次保留 publish 未勾选，运行。预览阶段 deploy 显示 Skipped 是正常的。
3. 打开刚才那次运行，等 build 变绿，在 Artifacts 下载 **retro-static**，全部解压后打开 index.html。试试首页第二页、归档里的《无题》、深色切换和相册。
4. 再运行一次，选择 main，勾选 **publish**。该次会按当前上游重新构建并验证。等 deploy 变绿，点部署页的 URL。仅 compiled 目录会进入 Pages。
5. 默认地址为 [选设备](https://storiedfrisk.github.io/RetroRenderer/)、[3DS](https://storiedfrisk.github.io/RetroRenderer/3ds/index.html)、[Wii U](https://storiedfrisk.github.io/RetroRenderer/wiiu/index.html)。以 Pages 显示的地址为准，路径区分大小写。深色版可直接收藏 3ds/night/index.html 或 wiiu/night/index.html。

工作流只读检出公开仓库 StoriedFrisk/StoriedFrisk.github.io 的 main 分支。它需要 index.html、css/index.css、img、page、文章和导航页位于仓库根目录或 public 子目录。无需上传 H 盘、update.7z 或 Hexo 配置。若看到 Repository not found 或缺少 index.css，先核对博客的发布分支和公开可读性。分支名不同就修改工作流第二个 checkout 的 ref。若仅有 Hexo 源码，请用后面的本地构建方案。

### 3. 按需开启自动更新

在新仓库 **Settings → Secrets and variables → Actions → Variables → New repository variable** 新建变量 `RETRO_AUTO_SYNC`，值填 `true`。开启后即允许定时任务自动发布，不需每次手动勾选。删除该变量或改成 false 可暂停定时发布。

计划时间为北京时间每天 09:23、21:23。GitHub 可能延迟执行。兼容站的 retro-version.txt 记录工具提交和博客提交。两者均无变化时跳过，读取失败时会重建。手动运行始终重新构建。若使用自定义域名，应同步调整工作流中的版本文件 URL。公开仓库连续 60 天无活动，GitHub 可能停用定时工作流，在 Actions 里重新启用即可。

## 无需构建的备选方式

只想先看真机能否连通，可在另一个空目录完整解压静态站包，确保 index.html、.nojekyll、3ds、wiiu 和 extras.js 直接位于根目录。在一个空仓库提交以上静态文件和 favicon.ico，Settings → Pages 选择 Deploy from a branch → main → /(root) → Save。静态包是本次快照，后续需要自己更新。不要把压缩包本身当网页上传。上面两种发布方式在一个仓库中选其一即可。

## 本地重建与验收

安装 64 位 Python 3.11 或 3.12 和中文字体。确认博客生成完成，在工具目录打开 PowerShell。

```powershell
.\rebuild.ps1 -Public 'H:\update\public'
```

如果本机不便直接执行 ps1，也可以逐行执行。

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe build.py 'H:\update\public' --out dist-local
.\.venv\Scripts\python.exe check.py dist-local 'H:\update\public'
.\.venv\Scripts\python.exe compat.py dist-local
```

输出目录需为空或尚不存在。脚本默认使用带时间戳的目录。部署时只使用输出目录里面的内容。同级文件 *-assets.json 列出外部图片，*-report.json 给出每篇的页数与切片数，二者都不需要发布。仅处理可信的本站构建产物。

### 真机测试顺序

1. 先在电脑打开已部署的入口，再用两台主机各开对应的设备直链。若出现连接或证书错误，先核对系统日期。可以在解压后的静态站根目录执行 `py -3 -m http.server 8080`，同一可信局域网内访问 http://电脑局域网IPv4地址:8080/3ds/ 或 /wiiu/。用完 Ctrl+C 停掉。不要从 H 盘根目录启动。
2. 如果局域网 HTTP 能打开而 Pages 连不上，重点检查设备的 HTTPS、证书和网络兼容性。GitHub Pages 的 HTTPS 发生在网页解析前，改 CSS 或 UA 无法修复握手错误。不要关闭原博客的安全设置。
3. 看标题、中文、卡片可点击范围、水平滚动条。试读《于我们之间的事》直至 Epilogue，中途切深色、打开文字目录跳章节，再回首页。连续打开十篇文章，留意内存不足及返回键。测量局域网首屏是否达到 3 秒以内，记录主机系统版本、网址和失败位置。外部链接需单独测试。

## 实现与限制

- 自动合并首页各分页，保留置顶顺序，按公开归档核对遗漏。正文按行间空白或段落切图，每页最多两块正文。深浅模式保持同一阅读页码。旧版 story.html、text.html 和设备入口可继续使用。
- 首页的中英文副标题用两张本地横幅轮换，头像借用博客原有 icon.png，点击可换提示。关闭 JavaScript 仍可阅读、翻页和切换深浅色。没有加载远程 Live2D 模型、评论、统计或嵌入式播放器。外部图片和站外链接可在文字版打开，图像正文中的文字不能直接点击。
- 本次快照的 67 处正文插图、10 张相册原图和 7 处外部卡片封面未下载。原文插图保留图注与链接，外部封面使用本地替代图。要补图，按 *-assets.json 的键将有权发布的文件放入工具目录的 assets 文件夹，例如 assets/story.jpg、assets/album-0-1.jpg。支持 jpg、jpeg、png、webp。重新构建后可看到对应正文插图或相册图。云端构建需要将选好的补图一并提交。旧版按首页序号命名的 card-N 需根据 URL 对照改名。
- 只支持当前博客的 Butterfly 页面结构。副标题、站点起始日和相册分组配图沿用这次的配置。深色正文和卡片单独渲染，横幅与封面共用。导航和纯文本仍依赖主机字库。Windows、GitHub 托管的 Chromium 与样站所用的 Qt WebEngine 字体和断行可能不同。

[Pages 发布来源](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [工作流权限](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) · [手动运行](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) · [定时触发](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)

## 转换前的 0.2 样站核验

| 项目 | 3DS | Wii U |
| --- | ---: | ---: |
| 布局宽度 | 320 px | 854 px |
| 文章 | 21 | 21 |
| 首页页数 | 11 | 7 |
| 单种配色的图像正文页数 | 118 | 92 |
| 单种配色的 HTML 总数 | 165 | 135 |
| 单页最大初始资源量 | 187,668 B | 323,687 B |

共 601 个 HTML，包含两套配色和设备入口。每套核对全部 441 个正文段落、标题、换行、强调、代码、页内锚点和本地资源。表内资源量按 HTML、初始图片和本地脚本文件大小相加，未计 HTTP 开销、解码内存与延迟切换的英文横幅。

样站使用 Qt WebEngine 的 Chromium 83 通过 CDP 生成，替代了当前环境中缺失的 Playwright Chromium 启动器。标准 Playwright 启动路径、Windows 脚本、线上 Actions 运行及主机真机仍待实测。字体或浏览器版本变化可能影响重建时的分页与文件大小。
