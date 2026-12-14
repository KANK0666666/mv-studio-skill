# 连接指南 · 让智能体带你配好第一条试唱

先选编导、音乐和视频。它们相互独立，任何一项都可以后配。**只用离线网页时，不需要配置文件或账户。**

| 任务 | 最短路径 | 其他选择 |
| --- | --- | --- |
| 编导 | 用当前 Agent 读取 `SKILL.md` | DeepSeek 官方 API、支持 JSON 输出的兼容对话服务 |
| 音乐 | 选已有音频 | [Suno 官方 MCP](suno.md)、外部音乐适配器 |
| 视频 | 现有 ComfyUI 实例 | [百炼万相、自定义异步视频 API](video-api.md)、已有补镜文件 |

## 1　把 Skill 放进 DeepSeek Harness

**项目安装。** 在你要做 MV 的项目根目录打开终端，运行一次。

```bash
git clone --depth 1 https://github.com/KANK0666666/mv-studio-skill.git .dsh/skills/mv-studio-skill
```

如果已为 Codex 装在同一项目的 `.agents/skills/mv-studio-skill`，支持共享目录的 DeepSeek Harness 也会查找这里。避免重复安装。手动解压时保证目录下第一层就是 `SKILL.md`，不要多套一层文件夹。

**开始使用。** 在 Harness 的 **设置 → 模型** 里确认能对话。选择这个项目作为工作区，打开新会话，发出这条指令。

> 请使用 mv-studio-skill。先定位 SKILL.md 和它同目录的 scripts，运行连接检查。告诉我哪些服务已经配置、哪些还需本人登录。只做离线检查，不调用模型生成歌或视频，不读取或打印密钥。

如果没有找到技能，先检查工作区。Git 项目应从仓库根目录安装。可让智能体直接打开项目下的 `.dsh/skills/mv-studio-skill/SKILL.md`。只有聊天能力的客户端可以给出分镜和参数，执行脚本需要工作区工具或独立终端。

参见 [DeepSeek Harness 入门](https://deepseek-harness.github.io/deepseek-harness/guide/quickstart) 与 [技能发现规则](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/skill/skill-filesystem/README.zh.md)。

## 2　不用手写 JSON

1. 进入技能目录。下文的命令均从含有 `SKILL.md` 的目录执行。按上面的命令安装时，先执行 `cd .dsh/skills/mv-studio-skill`。
2. 双击 [连接设置.html](../templates/连接设置.html)。选谁来编导、音乐从哪来、视频在哪生成。
3. 下载 `mv.config.json`，放到 `SKILL.md` 旁边。已有同名文件时先备份。这个文件只放路由和参数，**不要填密钥、素材签名链接或账号信息**。
4. 在终端运行检查。

```bash
python3 scripts/connect.py check
python3 scripts/mv.py doctor
```

第一条读配置，第二条检查媒体工具。检查输出的“已设置”只表示本地有对应项。`check --strict` 在所选服务配置不完整时返回非零状态，适合脚本判断。

<details>
<summary>喜欢手改配置，或者想让智能体帮忙填写？</summary>

```bash
python3 scripts/connect.py init
python3 scripts/connect.py check
```

`init` 从 [配置样例](connections.example.json) 建立新文件，已有配置时拒绝覆盖。如果要把配置保存在技能目录之外，设置 `MV_STUDIO_CONFIG` 指向你自己的 JSON 文件，脚本不会搜索或修改其他应用的设置。未指定地址、也没有配置文件时，默认使用当前智能体、本地歌曲和 ComfyUI。

工作流与映射文件的相对路径按技能根目录解析。命令行的 `--workflow` 优先于 `COMFYUI_WORKFLOW`。环境变量优先于配置文件，对应字段如下。

| 环境变量 | 配置字段 | 含义 |
| --- | --- | --- |
| `COMFYUI_URL` | `comfyui.url` | ComfyUI 服务根地址 |
| `COMFYUI_WORKFLOW` | `comfyui.workflow` | API 格式工作流路径 |
| `MV_PLANNER_MODEL` | `planner.model` | 独立编导模型 |
| `MV_VIDEO_URL` | `video.base_url` | 视频 API 根地址 |
| `MV_VIDEO_MODEL` | `video.model` | 视频 API 模型 |

如果你改了文件但命令仍使用旧设置，优先检查是否设置过同名环境变量。请勿发送整个环境变量清单。

</details>

## 3　编导的两种用法

### 已经在使用 DeepSeek 或其他 Agent

选 **当前智能体**，即 `planner.mode = agent`。利用当前会话规划分镜，无需再买一次独立接口。下面是一段可以交给智能体的任务。

> 这句歌前半句很轻，第二个字后才抬头。固定人物、时长和种子。先写一句演唱表演描述，只返回含 prompt 的 JSON，保存到 work/direction.json。不要调用视频生成。

也可把简报存为 `work/brief.txt`，用编导脚本生成一段可以粘贴到普通聊天窗口的提示，再把收到的纯 JSON 保存为 `work/direction.json`。

```bash
python3 scripts/director.py work/brief.txt --base work/pilot.json
python3 scripts/director.py work/brief.txt --base work/pilot.json --reply work/direction.json --out work/pilot-b.json
```

```json
{"prompt":"固定近景。她先垂眼吸气，唱完第二个字才看向镜头，延音时下巴放松，最后轻轻收口。"}
```

导入只接受一个 `prompt` 字段。原计划中的帧率、时长、种子、歌词和尺寸都保持不变。

### 在没有智能体的终端直接调用 DeepSeek

设置页选择 **DeepSeek 官方 API**。默认根地址为 `https://api.deepseek.com`，模型名可改。先从 [下一首试唱](../templates/下一首试唱.html) 保存 `work/pilot.json`，再新建纯文本 `work/brief.txt`，只放你允许交给编导的文字。

```bash
# 联网只读，只检查有没有列出所选模型
python3 scripts/connect.py probe deepseek --ask

# 仅预览将发送的简报，不联网
python3 scripts/director.py work/brief.txt --base work/pilot.json

# 发送一次文字请求，可能产生语言模型费用
python3 scripts/director.py work/brief.txt --base work/pilot.json --out work/pilot-b.json --send --ask
```

`--ask` 让你在**自己的终端**临时输入密钥，输入时不显示。已由本进程安全注入密钥时无需再输。不要把密钥发给聊天助手。只会发送简报、时长、画幅和固定编导指令，不上传原图、歌曲、剪辑工程或完整参数文件。脚本不会自动开始制作视频。

兼容对话服务选 `compatible`。填入厂商给出的 HTTPS 根地址和模型名。如果协议使用 `/v1`，保留这一段。服务需要接受 `POST /chat/completions`、JSON 对象输出和 Bearer 认证。模型列表探测另外依赖 `GET /models`，有些兼容服务并不提供此接口。

依据 [DeepSeek API 快速入门](https://api-docs.deepseek.com/zh-cn/)、[模型列表](https://api-docs.deepseek.com/zh-cn/api/list-models/) 与 [JSON 输出](https://api-docs.deepseek.com/zh-cn/guides/json_mode/)。

## 4　把音乐和视频接上

- **音乐**　已有音频直接使用。选 Suno 时，再按 [Suno 连接手册](suno.md) 到当前客户端授权。
- **ComfyUI**　打开你平常用的画布，复制服务根地址及端口，去掉查询参数和界面片段。云端保留网关要求的前缀。工作流选已有 API 格式 JSON，或使用内置示例。受保护的 HTTPS 网关可选择 Bearer。
- **视频 API**　按 [视频接口手册](video-api.md) 选择百炼或另一家提供异步任务的服务。配置只改变调用路线，不会自动转交素材。

```bash
# 仅当选择 ComfyUI 时使用。联网查节点和可枚举权重，不传图、不排队
python3 scripts/connect.py probe comfyui

# 先本地裁切和预览，video.py 按配置选择视频后端
python3 scripts/mv.py prepare work/pilot.json --image work/face.png --song work/voice.wav --out work/S01-a
python3 scripts/video.py plan work/S01-a
```

## 5　凭据放在哪里

| 当前选择 | 本地进程可用的变量 | 不设置时 |
| --- | --- | --- |
| 当前智能体 | 无 | 由现有宿主管理 |
| DeepSeek 官方 API | `DEEPSEEK_API_KEY` | 运行时加 `--ask` |
| 其他兼容编导 | `MV_PLANNER_KEY` | 运行时加 `--ask` |
| Suno | 无 | 在 MCP 客户端走 OAuth |
| ComfyUI | 仅 Bearer 网关需要 `MV_COMFY_KEY` | 普通实例无需设置 |
| 百炼万相 | `DASHSCOPE_API_KEY` | 运行时加 `--ask` |
| 自定义视频 API | `MV_VIDEO_KEY` | 运行时加 `--ask` |

只在受信任的环境中执行。使用其他服务时先核对域名，独立的凭据只交给对应服务。脚本不会读取系统钥匙串，也不自动载入环境文件。框架已经替你注入的凭据无需写到 JSON。

## 一分钟排查

| 看到的现象 | 下一步 |
| --- | --- |
| 聊天能用，脚本却提示缺少密钥 | 若只是使用当前助手，选 `agent`。独立编导 API 才需要单独授权 |
| 本地检查通过，仍无法生成 | 本地检查只看配置。根据服务做只读探测或在客户端测试连接 |
| ComfyUI 地址正确，节点检查失败 | 核对服务前缀、工作流格式、节点版本和权重文件名。先读 [生成手册](generation.md) |
| 查不到 Suno | 在当前会话检查 MCP 是否可见，确认连接已启用、名称一致并完成授权 |
| 401 / 403 / 404 / 429 | 分别检查登录或密钥、权限与地域、地址、限流或配额。先确认有没有已提交的任务 |
| 下载超时或视频还在排队 | 保留目录与任务记录，重新运行 `receive`，不要重新提交 |
| 双击网页只看到源码 | 下载并完整解压，从文件夹里用浏览器打开 HTML |

[回到首页](../README.md)　·　[工作流节点和模型](generation.md)　·　[逐帧返修](repair.md)
