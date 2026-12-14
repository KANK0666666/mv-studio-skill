<div align="center">

# MV Studio

**从一句试唱开始，做一支让人相信她正在唱的 MV。**

[下载完整工具](https://github.com/KANK0666666/mv-studio-skill/archive/refs/heads/main.zip)　 · 　[成片与版本](https://github.com/KANK0666666/mv-studio-skill/releases/tag/v1.1.0)　 · 　[安装](#安装)　 · 　[连接指南](references/connections.md)　 · 　[English](#english)

</div>

[![Play It Louder，舞台上的主唱。点击下载 720p 手机版](docs/performance.jpg)](https://github.com/KANK0666666/mv-studio-skill/releases/download/v1.1.0/Play-It-Louder-720p.mp4)

<div align="center">

[**下载示范 MV《Play It Louder》**](https://github.com/KANK0666666/mv-studio-skill/releases/download/v1.1.0/Play-It-Louder-720p.mp4)　 · 　02:17　 · 　720p　 · 　24 fps　 · 　66.6 MiB

</div>

我最在意的是歌手开口前的那口气，唱完一句后望向台下的眼神，还有脚踩下去时，踏板上的红灯究竟在哪一拍熄灭。

MV Studio 把这支片子的制作经验整理成一套 **Agent Skill**。你可以让 DeepSeek、Codex、Claude Code 或其他能读技能、执行命令的智能体带你做分镜、试唱和剪辑。也可以先关掉聊天窗口，用随包附送的离线网页慢慢看片。

**模型无关。** 默认用现有歌曲和 ComfyUI。可另接 [DeepSeek API](references/connections.md)、[Suno MCP](references/suno.md) 和 [视频生成 API](references/video-api.md)。只在需要时配置，离线练习无需账号和生成额度。

## 先看三个镜头

| ![踩下踏板，红灯还亮着](docs/pedal.jpg) | ![主唱递过话筒，两人相视而笑](docs/duet.jpg) | ![全景里主唱跳起来，发梢、手和脚都在画面内](docs/jump.jpg) |
| :--- | :--- | :--- |
| **00:27　该修的速度** | **01:46　值得留的停顿** | **02:07　值得补的一镜** |
| 旧版把这一脚加速到 1.90 倍。改回原速，剪短重复踩压，只给移动的脚面和裤脚一点运动模糊。 | 话筒递过去，等她唱完，两个人看着对方笑了。要是踩着最后一个字就切走，这个笑也跟着没了。这一镜沿用原版。 | 近景在最高点裁掉了头发。换全景，提前六帧进场，让蓄力、腾空、落地和屈膝都看得见。 |

**试着找到红灯熄灭的一帧。** 下载上方成片和工具包，解压后双击 `templates/点这里看片.html`。选取影片，保持 **24 fps**，点「载入本片的记录」，选择 [references/play-it-louder.review.json](references/play-it-louder.review.json)。六个标记带你看完上面三个镜头。点 **F682**，按一次 ←，再按一次 →。

这里的帧号从 F0 开始。红灯熄灭的时间保留在 **28.42 秒**。动作看起来更自然，鼓点还在原来的位置。

> 示例片来自一次已完成的制作，包含逐镜选择和人工返修。公开版提供制作方法、可运行的工具和练习，不含原始人物素材、分轨、模型权重和私人工程。成片单独放在 Release，下载代码不会顺带下载影片。

## 找到你的第一步

| 现在手里有什么 | 从这里开始 | 做完会得到 |
| --- | --- | --- |
| 一段感觉不太对的视频 | [点这里看片](templates/点这里看片.html) | 带镜号、帧号和问题描述的清单 |
| 两版剪辑 | [逐镜对照](templates/逐镜对照.html) | 对齐同一落点，判断新版有没有改善 |
| 一张人物图和一首歌 | [下一首试唱](templates/下一首试唱.html) | 取好一句的 `pilot.json` |
| 想接自己的服务 | [连接设置](templates/连接设置.html) | 无需手写的 `mv.config.json` |
| 还没有任何素材 | [七秒练习](#七秒练习) | 可重复制作的测试片、卡点和返修示例 |

在 GitHub 点 HTML 文件会看到源码。请先[下载并解压](https://github.com/KANK0666666/mv-studio-skill/archive/refs/heads/main.zip)，再用浏览器双击打开。四个页面都能单独离线使用，无外部依赖，不上传素材。推荐使用固定帧率的 H.264/AAC MP4。

<details>
<summary><strong>展开三套制作工具的操作与快捷键</strong></summary>

### 01　[点这里看片](templates/点这里看片.html) · 把“这里不对”变成可执行的记录

拖入影片，按空格暂停，左右方向键移动一帧。写上镜号和问题，按 M 或点击标记。导出 JSON 后可在同一版影片上重新载入并跳回原位。关闭前记得保存。

### 02　[逐镜对照](templates/逐镜对照.html) · 判断新版有没有变好

左右各放一个版本，默认 0.5×，只听一条音轨。新版多两帧片头就把 B 偏移设为 +2。用 I、O 选一段，按 L 循环，最后切回 1×。浏览器按时间定位，关键帧要用固定帧率源文件复核。

### 03　[下一首试唱](templates/下一首试唱.html) · 先唱一句再做整首

选参考图，拖动音频波形，试听从闭唇到收音的一句。预览裁切，调整镜号、起点、帧数、画幅、种子和表演描述。下载的 `pilot.json` 只含参数。改用其他工作流时，切到“通用工作流”即可调整生成帧率。

</details>

## 安装

在**你的 MV 项目根目录**打开终端，选择一种客户端，运行相应的一行命令。已有 Git 时，安装 Skill 一般只要一分钟。媒体工具、模型和服务按需要另配。

**[DeepSeek Harness](references/connections.md)**

```bash
git clone --depth 1 https://github.com/KANK0666666/mv-studio-skill.git .dsh/skills/mv-studio-skill
```

用 Harness 打开这个项目，新建会话，请它使用 `mv-studio-skill`。已在同一项目的 `.agents/skills` 安装过时，先检查能否直接发现技能。

**[Codex](https://developers.openai.com/codex/skills/)**

```bash
git clone --depth 1 https://github.com/KANK0666666/mv-studio-skill.git .agents/skills/mv-studio-skill
```

重新打开项目，在会话中输入 `$mv-studio-skill` 和目标。

**[Claude Code](https://code.claude.com/docs/en/skills)**

```bash
git clone --depth 1 https://github.com/KANK0666666/mv-studio-skill.git .claude/skills/mv-studio-skill
```

在项目会话里输入 `/mv-studio-skill` 和目标。

<details>
<summary>手动安装、其他智能体与版本更新</summary>

下载 ZIP，解压后把包含 `SKILL.md` 的整层目录改名为 `mv-studio-skill`，放进客户端的技能目录。使用其他兼容 [Agent Skills](https://agentskills.io/specification) 的宿主时，让它读取 [SKILL.md](SKILL.md)，并按需开放项目文件与命令执行能力。普通聊天网页可以帮你写分镜，执行命令需要独立终端。

用 Git 安装的用户可在技能目录运行 `git status --short` 检查修改，确认后执行 `git pull --ff-only`。手动安装的用户先备份自己的配置、工作流和作品，再把新版解压到单独目录。

</details>

### 把这段话发给智能体

> 使用 mv-studio-skill，先找到 SKILL.md。帮我检查本地配置，用听得懂的话告诉我哪些已就绪、哪些还缺。我要用当前智能体编导，先用自己的歌，视频优先 ComfyUI。请先跑离线练习，再给我一份五秒试唱计划。不要上传素材、请求付费生成或读取密钥内容。

## 连接你常用的工具

**已经用 DeepSeek 在对话？** 选择「当前智能体」即可沿用这次会话。只有想从终端独立调用模型时，才需要选「DeepSeek 官方 API」。视频模型、音乐服务和编导模型可以分别更换。

1. 双击 `templates/连接设置.html`。依次选择编导、音乐和视频。没有准备好的服务可以先跳过。
2. 下载 `mv.config.json`，放到与 `SKILL.md` 同一目录。已有配置先备份。这个文件不存密钥。
3. 进入**技能目录**再运行下方命令。以 DeepSeek Harness 为例，先执行 `cd .dsh/skills/mv-studio-skill`。下文命令均从含 `SKILL.md` 的目录执行。

```bash
python3 scripts/connect.py check
python3 scripts/mv.py doctor
```

没有配置文件也能运行检查。脚本会给出缺少的项目和下一步。需要空白配置时运行 `python3 scripts/connect.py init`。只使用网页时可以跳过命令行。

| 想做的事 | 跟着哪份教程 | 能确认什么 |
| --- | --- | --- |
| DeepSeek 或兼容模型写表演描述 | [安装、配置、单独调用与排错](references/connections.md) | 检查模型列表，只改演唱描述，保留帧数和种子 |
| 让智能体用 Suno | [按客户端设置 MCP](references/suno.md) | 通过官方页面授权，先验证连接、用量与曲库可读 |
| 一张图和一段音频驱动演唱 | [ComfyUI 节点与权重表](references/generation.md) | 核对实例节点、可枚举模型和工作流 |
| 想换成视频生成服务 | [万相与自定义视频 API](references/video-api.md) | 核对字段，提交一次，按任务编号取回 |
| 已有歌曲或补拍镜头 | [文件导入与自定义适配器](references/generation.md) | 检查本地音轨或视频，保存副本 |

本地配置检查不涉及登录。Suno 的授权由客户端完成。在线模型、分轨或生成服务可能收费，执行前核对报价、素材范围和授权。请勿在聊天、配置文件或公开 Issue 中粘贴凭据。

## 七秒练习

这是一段本地生成的几何动画，能独立复现那一脚遇到的节奏问题。需要 Python 3.10+、FFmpeg 和 ffprobe，编码器需要 libx264 和 AAC。Windows 可将 `python3` 换成 `py -3`。

```bash
python3 scripts/mv.py doctor
python3 scripts/selftest.py --demo work/demo
```

打开 `work/demo/cut.mp4`。跳到 **F84（3.5 秒）**，方块正好触线。退到 F79，下一帧突然多走了一截。能看见这个变化，你就找到了第一个需要复查的点。

要看修前修后的区别，在自己的 Python 环境安装可选的返修依赖，再换一个新目录运行。不会覆盖原文件。

```bash
python3 -m pip install numpy opencv-python-headless
python3 scripts/selftest.py --demo work/compare
```

把 `work/compare/cut.mp4` 和 `work/compare/fixed.mp4` 放入对照页。观察 F79 → F80 的移动距离和 F84 的接触时刻。脚本还会验证音轨内容是否一致。详见 [逐帧返修练习](references/repair.md)。

## 从一句歌到整条 MV

| 阶段 | 关键操作 | 过关再继续 |
| --- | --- | --- |
| 1　拆参考 | 采样网格、看机位、找切镜理由 | 形成原创分镜和表演意图 |
| 2　定歌曲、排分镜 | 锁定混音，标换气、重音、收音 | 分清母带时间、源帧和成片帧 |
| 3　单句试唱 | 先做一个 3–6 秒的无遮挡近景 | 四处口型可信，眼神和气息连贯 |
| 4　生成出镜 | 用 ComfyUI 逐镜出片，难镜单独补 | 人物、服装、光线和动作持续一致 |
| 5　卡点剪辑 | 倒推动作入点，原速剪接，只用一条母带 | 踩下、抬头、回稳都落在预期位置 |
| 6　逐帧返修 | 先去不必要的变速，再试局部模糊和微跳校正 | 对照原版，检查帧数、音轨与观看感受 |

完整步骤见 [SKILL.md](SKILL.md)。分镜和卡点看 [制作手册](references/production.md)，修镜看 [返修手册](references/repair.md)。

## 跑通第一条试唱

**先在本地做准备。** 把获准的参考图和人声放在 `work/`，用试唱页保存 `work/pilot.json`，或复制[示例参数](references/pilot.json)。这组参数是 77 帧、16 fps，共 4.8125 秒。

```bash
python3 scripts/mv.py prepare work/pilot.json --image work/face.png --song work/voice.wav --out work/S01-a
python3 scripts/video.py plan work/S01-a
```

**以 ComfyUI 为例。** 选择 ComfyUI，填入本地或云端实例根地址，也可以设置 `COMFYUI_URL`。内置 [Wan 演唱工作流](workflows/wan-s2v.json) 使用参考图与声音，要求 16 fps、`4n+1` 帧。另有 [无权重诊断图](workflows/check.json) 测试收发，只输出有声静帧。两者都可以更换成与自己实例匹配的 API 格式 JSON。

```bash
# 已在配置里填写地址时，跳过这一行。演示域名需要替换
export COMFYUI_URL="https://comfy.example.org"
python3 scripts/connect.py probe comfyui
```

检查裁切、人声和实例，确认授权和费用。**下面的 `submit --send` 会把输入交给选定的服务并提交一次。** 若网络中断，先查原任务，切勿重复下单。

```bash
python3 scripts/video.py submit work/S01-a --send
python3 scripts/video.py receive work/S01-a --wait 900
python3 scripts/mv.py check work/S01-a/result-01.mp4
```

先开声音看一遍，再半速检查闭唇、起音、延音和收音。记录实测帧率。某一个字不自然，优先重选那一句。只有确认表演可信以后，再扩到下一镜。

<details>
<summary><strong>仓库地图与离线测试</strong></summary>

```text
mv-studio-skill/
├── SKILL.md       六阶段制作指令
├── README.md      本页
├── LICENSE        个人学习许可
├── docs/          首页剧照
├── references/    制作手册、接口说明、参数样例和六个看片标记
├── scripts/       配置、编导、生成、剪辑、检测与返修
├── templates/     三套制作网页和一套配置向导
├── workflows/     两份可替换的 ComfyUI 节点表
└── tests/         离线接口测试
```

```bash
python3 -B -m unittest discover -s tests -v
python3 -B scripts/selftest.py
```

第一条用模拟响应验证配置与任务处理。第二条实际调用 FFmpeg，验证媒体准备、工作流编译、混合帧率剪辑和音轨。安装可选依赖后还会验证局部返修。这些测试不调用收费服务。真实生成质量以你自己的一句试唱为准。

</details>

## 继续学习与联系

个人非商业学习免费。商业项目、接单、获利内容、企业及其他组织使用，须先取得书面许可。示范片与剧照供观看和学习，不随工具许可另行授权转载或商用。

- [8K黑猫技能库](https://github.com/KANK0666666/8k-cat-skills) · [GitHub 主页](https://github.com/KANK0666666) · [X @LinMI7362](https://x.com/LinMI7362) · [抖音 8K黑猫](https://www.douyin.com/user/MS4wLjABAAAAgjrLzWFwds-V6JdD04abIiocwmHGQHkOUdlLQep8dE0-zCW4YPD3hjnhOlfDbqez)
- 抖音号 **74258862383**，快手搜 **8K黑猫**。
- [反馈问题](https://github.com/KANK0666666/mv-studio-skill/issues) 时写明步骤、帧率、预期和实际表现。请勿贴私人素材、访问凭据或完整环境日志。
- 授权咨询可通过 [X](https://x.com/LinMI7362) 联系作者。源码公开，适用 [8K黑猫个人学习许可](LICENSE)。工具许可不包含第三方模型、音乐、肖像或其他素材的授权。

## English

MV Studio is a model-agnostic Agent Skill for realistic singing videos. Plan a short vocal test, check lip sync, cut to the music and repair motion frame by frame. Start with the [finished film](https://github.com/KANK0666666/mv-studio-skill/releases/tag/v1.1.0) or run `python3 scripts/selftest.py` for a local rehearsal. Four standalone HTML pages cover review, comparison, vocal test planning and setup. Use a tool-enabled agent with ComfyUI, or configure optional DeepSeek, Suno MCP and video API connections. Free for personal, non-commercial learning. Commercial and organizational use requires prior written permission. See the [license](LICENSE).

---

8K黑猫 / @LinMI7362
