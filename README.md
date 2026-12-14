# MV Studio · 写实演唱 MV 制作与逐帧返修

**为什么同样是 24 帧，踩下去那一脚却像快进？** 有时节拍是对的，问题只出在相邻两帧。把整段放慢会错过重音，把整张画面模糊又会糊掉表情。

这套 Skill 带你从一句试唱开始，做出能逐镜复查的演唱 MV。已经有成片，也可以直接用三张离线网页找到问题，保住踩下、抬眼、收音的那一帧，只修附近的动作。

**[下载整套工具](https://github.com/KANK0666666/mv-studio-skill/archive/refs/heads/main.zip)**　·　[跟做 7 秒练习](references/repair.md)　·　[六阶段操作手册](SKILL.md)　·　[8K黑猫技能库](https://github.com/KANK0666666/8k-cat-skills)

> **模型无关，支持 DeepSeek + ComfyUI。** 让由 DeepSeek 或任意其他模型驱动、能读取 Skill 并调用本地命令的智能体负责分镜和调度，ComfyUI 负责生成。你可以更换智能体、视频工作流、音乐来源和补镜工具。只想看片，连智能体也不用装。
>
> **个人非商业学习免费。** 商业使用、接单、获利内容以及企业或其他组织使用，须先取得作者书面许可。详见 [使用许可](LICENSE)。

## 第一次来，选一条路

| 你手里有什么 | 第一步 | 你会得到什么 |
| --- | --- | --- |
| 一条想修的成片 | 下载解压，双击 `templates/点这里看片.html` | 标好时间和帧号的返修清单 |
| 修前、修后两个版本 | 双击 `templates/逐镜对照.html` | 同一动作的原速、半速和逐帧对照 |
| 一张人物图、一首歌 | 双击 `templates/下一首试唱.html` | 能直接输入脚本的 `pilot.json` |
| 还没有素材 | 跑下方离线练习 | 自动生成一段有节拍、能逐帧检查的测试片 |

GitHub 上点击 HTML 文件看到的是源码。请先下载解压，用现代浏览器打开本地文件。三页互相独立，**无外部依赖、无需登录、不自动上传文件**。浏览器建议使用固定帧率 H.264 / AAC 的 MP4。手动选择与影片一致的帧率，起始帧为 F0。

## 三张网页，解决三件具体的事

### 01　[点这里看片](templates/点这里看片.html) · 把“这里不对”变成可执行的记录

拖入影片，按空格暂停，左右方向键移动一帧。写上镜号和问题，按 M 或点击标记。导出 JSON 后可在同一版影片上重新载入并跳回原位。关闭前记得保存。

### 02　[逐镜对照](templates/逐镜对照.html) · 判断新版有没有变好

左右各放一个版本，默认 0.5×，只听一条音轨。新版多两帧片头就把 B 偏移设为 +2。用 I、O 选一段，按 L 循环，最后切回 1×。浏览器按时间定位，关键帧要用固定帧率源文件复核。

### 03　[下一首试唱](templates/下一首试唱.html) · 先唱一句再做整首

选参考图，拖动音频波形，试听从闭唇到收音的一句。预览裁切，调整镜号、起点、帧数、画幅、种子和表演描述。下载的 `pilot.json` 只含参数。改用其他工作流时，切到“通用工作流”即可调整生成帧率。

## 约 1 分钟安装 Skill

在自己的项目根目录打开终端，选择一种。需要 Git。下面只安装技能，模型权重和媒体工具另配。

**Codex** · [项目技能目录说明](https://developers.openai.com/codex/skills/)

```bash
git clone --depth 1 https://github.com/KANK0666666/mv-studio-skill.git .agents/skills/mv-studio-skill
```

重新打开项目，在对话中输入 `$mv-studio-skill` 并说明目标。

**Claude Code** · [项目技能目录说明](https://code.claude.com/docs/en/skills)

```bash
git clone --depth 1 https://github.com/KANK0666666/mv-studio-skill.git .claude/skills/mv-studio-skill
```

在项目中输入 `/mv-studio-skill` 并说明目标。

**DeepSeek 或其他模型驱动的 Agent** · 把解压后的完整文件夹交给支持 [Agent Skills](https://agentskills.io/specification) 的宿主，或让它先读根目录的 `SKILL.md`。赋予它所需的项目文件读写和脚本执行能力即可。普通聊天窗口可以帮你写分镜与命令，需要你在自己的环境执行。

可以直接发这段话给智能体。

> 读取 mv-studio-skill。先检查环境，用离线练习片验证工具。然后根据我的歌和参考图做一条约 5 秒试唱计划，标出闭唇、起音、延音和收音。只准备文件和检查工作流，暂不上传或生成。

## 零生成费用的第一课

以下命令都在**下载或克隆得到的技能目录**执行。需要 Python 3.10+、FFmpeg 和 ffprobe，编码器需要 libx264 和 AAC。Windows 可将 `python3` 换成 `py -3`。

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

## 配置 ComfyUI，跑通第一条试唱

1. 准备能访问标准 HTTP 接口的单卡或云端 ComfyUI 实例。把 `COMFYUI_URL` 设为自己的服务根地址。独立鉴权或接口不同的托管平台需要兼容网关或适配器。
2. 在实例上准备与工作流匹配的节点和模型。内置 [Wan 演唱工作流](workflows/wan-s2v.json) 使用参考图和音频，要求 16 fps、`4n+1` 帧。另有 [无权重诊断工作流](workflows/check.json) 验证收发，只输出有声静帧。两份都是可替换的 API 格式 JSON。
3. 在 `work/` 放入参考图、歌声和网页导出的参数。没有参数时可先复制 [示例](references/pilot.json)。先运行本地准备和检查。

```bash
python3 scripts/mv.py prepare work/pilot.json --image work/face.png --song work/voice.wav --out work/S01-a
python3 scripts/comfy.py plan work/S01-a --workflow workflows/wan-s2v.json
```

核对裁切和歌声。下面的示例域名必须换成自己的地址。**只有带 `--send` 的提交才会把素材发给实例，实际生成可能收费。** 每次新建一个镜头目录。提交结果不确定时，先看实例历史。

```bash
export COMFYUI_URL="https://comfy.example.org"
python3 scripts/comfy.py submit work/S01-a --workflow workflows/wan-s2v.json --send
python3 scripts/comfy.py receive work/S01-a --wait 900
python3 scripts/mv.py check work/S01-a/result-01.mp4 --fps 16 --frames 77
```

一个镜头确认后再继续。工作流里的模型名、预先上传、可插拔音乐与高阶补镜接口见 [生成与适配器](references/generation.md)。实际生成质量取决于输入、模型、节点版本和实例资源。离线自检不能代替一次真实试唱。

## 继续学习与联系

- [8K黑猫技能库](https://github.com/KANK0666666/8k-cat-skills) · [GitHub 主页](https://github.com/KANK0666666) · [X @LinMI7362](https://x.com/LinMI7362) · [抖音 8K黑猫](https://www.douyin.com/user/MS4wLjABAAAAgjrLzWFwds-V6JdD04abIiocwmHGQHkOUdlLQep8dE0-zCW4YPD3hjnhOlfDbqez)
- 抖音号 **74258862383**，快手搜 **8K黑猫**。
- [反馈问题](https://github.com/KANK0666666/mv-studio-skill/issues) 时写明步骤、帧率、预期和实际表现。请勿贴私人素材、访问凭据或完整环境日志。
- 授权咨询可通过 [X](https://x.com/LinMI7362) 联系作者。源码公开，适用 [8K黑猫个人学习许可](LICENSE)。工具许可不包含第三方模型、音乐、肖像或其他素材的授权。

## English summary

MV Studio is a model-agnostic Agent Skill for realistic singing videos. Use DeepSeek or another tool-enabled agent with ComfyUI to plan a vocal test, generate shots, edit to music and review motion frame by frame. Three standalone HTML tools run offline. Start with `python3 scripts/selftest.py` for a synthetic rehearsal. No weights or footage are bundled. Free for personal, non-commercial learning. Commercial and organizational use requires prior written permission. See [LICENSE](LICENSE).

---

8K黑猫 / @LinMI7362
