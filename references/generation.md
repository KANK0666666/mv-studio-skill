# 从试唱参数到生成实例

首次使用先看 [连接设置](connections.md)。本文的 `scripts/comfy.py` 直连 ComfyUI。希望按配置在 ComfyUI 和 [视频 API](video-api.md) 间切换时，使用 `scripts/video.py`。用 [Suno MCP](suno.md) 取得获准的音频后，可以从下面第一步继续。

## 分清三件事

- **智能体**读取 `SKILL.md`，分析参考、组织分镜、选择命令、检查返回值。可使用 DeepSeek 或其他模型。若产品只有聊天界面，没有文件与命令工具，就把脚本交给人来运行。支持工具调用的宿主还需要实现工具本身，见 [DeepSeek 工具调用说明](https://api-docs.deepseek.com/guides/tool_calls/)。
- **ComfyUI** 根据工作流生成视频。模型权重装在实例上。脚本不指定设备、显卡数量或服务商。单卡和云端均可使用适合其资源的工作流。
- **脚本、三套制作工具和连接设置页**负责切音频、准备输入、提交、收片、剪辑和验收。网页不发起生成，也不自动加载外部资源。点击作者链接时才会打开外部网站。

## 1 · 准备一条试唱

双击 [下一首试唱](../templates/下一首试唱.html)，用将要切片的同一份音频选择起点。导出 `pilot.json` 放到 `work/`。也可从 [样例](pilot.json) 起步。替换输入文件后运行下列命令。

```bash
python3 scripts/mv.py prepare work/pilot.json --image work/face.png --song work/voice.wav --out work/S01-a
python3 scripts/comfy.py plan work/S01-a --out work/S01-a/compiled.json
```

`prepare` 生成 `face.png`、`voice.wav`、`pilot.json`。参考图会居中裁切并转为 RGB，音频为 48 kHz 双声道。音源不够长就停止。例子从 F0 开始，77 帧 / 16 fps = 4.8125 秒，共 231000 个采样点。检查起音和下巴，再提交。

`plan` 只编译 API 节点表并检查已知约束，不会上传，也无法在离线状态判断实例是否装齐模型。请使用自己可信的工作流，不要盲目执行来源不明的节点。

## 2 · 选择一张工作流

| 模板 | 作用 | 所需节点或模型 |
| --- | --- | --- |
| [check.json](../workflows/check.json) | 诊断上传、排队、封装、取回。输出有声静帧视频，不模拟演唱 | LoadImage、LoadAudio、RepeatImageBatch、CreateVideo、SaveVideo |
| [wan-s2v.json](../workflows/wan-s2v.json) | 单段声音和参考图驱动演唱 | 支持 WanSoundImageToVideo 的 ComfyUI、视频保存节点和下列四种权重 |

### 演唱示例的模型文件

以下是示例节点选用的文件名，模型不随项目分发。下载前先看来源、许可、实例内存和存储空间。参考 [ComfyUI 官方示例](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/video_wan2_2_14B_s2v.json) 和 [声音驱动节点实现](https://github.com/Comfy-Org/ComfyUI/blob/master/comfy_extras/nodes_wan.py)。

| 实例内相对目录 | 节点 | 示例文件 |
| --- | --- | --- |
| `models/diffusion_models` | UNETLoader | `wan2.2_s2v_14B_fp8_scaled.safetensors` |
| `models/text_encoders` | CLIPLoader | `umt5_xxl_fp8_e4m3fn_scaled.safetensors` |
| `models/audio_encoders` | AudioEncoderLoader | `wav2vec2_large_english_fp16.safetensors` |
| `models/vae` | VAELoader | `wan_2.1_vae.safetensors` |

这张图使用原生节点的 16 fps 时间基准。帧数取 `4n+1`，如 49、65、77，宽高用 16 的倍数。提示词写给正向编码器，歌词仅作记录，真实发音来自音频。示例计算量较大。资源不足时更换实例上已跑通的轻量工作流，不能靠更换智能体模型降低视频节点的内存需求。

## 3 · 连接、提交一次、按原编号取回

可以在 `mv.config.json` 设置 `comfyui.url`，也可用下例的环境变量覆盖。请换成自己的实例根地址。受保护的 HTTPS 网关可选择 `bearer`，通过 `MV_COMFY_KEY` 或提交和接收时的 `--ask` 提供凭据。不要把管理页面、共享页面、`/prompt` 或带凭据的地址填进来。

```bash
export COMFYUI_URL="https://comfy.example.org"
```

PowerShell 中使用 `$env:COMFYUI_URL = "https://comfy.example.org"`。远端应使用安全连接。脚本支持根地址下的路径前缀，使用 [标准 ComfyUI 服务路由](https://docs.comfy.org/development/comfyui-server/comms_routes)。托管平台若使用独立认证、签名或不同接口，请由自己的网关提供兼容路由，或自行替换 `Client`。不要把访问凭据写入工作流、示例或仓库。

```bash
# 仍然不发送，核对节点数
python3 scripts/comfy.py submit work/S01-a

# 以下命令会上传参考图和声音，并提交一次。云端可能计费。
python3 scripts/comfy.py submit work/S01-a --send

# 只查询，不会再次提交
python3 scripts/comfy.py receive work/S01-a --wait 900
python3 scripts/mv.py check work/S01-a/result-01.mp4 --fps 16 --frames 77
```

1. `--send` 先请求 `/object_info`，检查节点和可枚举的模型列表。上传经准备的两份媒体到 `/upload/image`，再向 `/prompt` 发出一次请求。工作流和描述也会随任务传给实例。
2. 如果实例不接受音频上传，先用实例界面把已准备的图片和音频放入输入区，再在提交命令上加 `--preloaded face.png voice.wav`。名称要和实例中的相对文件名一致。不会再次上传。
3. 脚本在请求前创建 `submission.json`，成功后保存 `job.json`。同一个目录不会再次排队。网络中断只有前一份记录时，先查看实例队列和历史。不要删掉记录后盲目重试。
4. `receive` 查询 `/history/{prompt_id}`，从 `/view` 取回输出并解码检查。支持保存到输出区的 MP4、MOV、MKV、WebM。默认只查一次，`--wait` 指定轮询窗口，单次网络请求另有超时。接收超时可以重复运行同一条 `receive`。
5. 要先做诊断，请另建一个试唱目录，给 `plan` 和 `submit` 都加 `--workflow workflows/check.json`。诊断图不需要生成权重，真实提交依然会占用实例资源。诊断通过不代表口型通过。

## 4 · 换成自己的工作流

在 ComfyUI 里先手工跑通一镜，导出 **API 格式** JSON。顶层是节点编号，每个节点含 `class_type` 和 `inputs`。不要使用带画布坐标、`nodes` 数组和连线列表的编辑器文件。

将相应输入的整个值改成下表占位符。保留双引号，脚本会在解析 JSON 后还原数字类型，避免引号和换行破坏提示词。

| 值 | 类型 | 用途 |
| --- | --- | --- |
| `"{{image}}"`、`"{{audio}}"` | 字符串 | 必填，参考图和音频的实例输入名 |
| `"{{prompt}}"` | 字符串 | 表演描述 |
| `"{{seed}}"` | 整数 | 固定随机种子，便于单变量对照 |
| `"{{width}}"`、`"{{height}}"` | 整数 | 尺寸 |
| `"{{frames}}"`、`"{{fps}}"` | 整数、数值 | 源片帧数及生成帧率 |
| `"{{prefix}}"` | 字符串 | 按镜号生成的输出前缀 |

```bash
python3 scripts/comfy.py plan work/S01-a --workflow work/custom.json --out work/preview.json
```

核对保存节点和所有连线，正式提交时复用相同的 `--workflow` 参数。自定义图还应自行检查帧长、画幅、模型加载和节点版本要求。纯文生视频或无音频的补镜可用下方文件适配器。

## 5 · 音乐与补镜独立更换

最简单的方法是先在任意获准的工具制作歌曲或单个镜头，再导入本地成品。导入会检查媒体轨和扩展名，随后无损复制。

```bash
python3 scripts/adapters.py music --file work/song.wav --out work/mix.wav
python3 scripts/adapters.py retake --file work/alternate.mp4 --out work/detail.mp4
```

需要自动化时，另写受信任的 Python 适配器。它的工作目录是请求文件所在目录，标准输入接收一个 JSON 对象，标准输出只返回一个 JSON 对象。音乐和补镜的 `kind` 分别为 `music` 与 `retake`。`id` 用来核对任务，路径相对请求文件。

```json
{"schema":"mv-request/1","kind":"music","id":"M01","brief":"清晰主唱，开头留一口气","source":"song.wav"}
```

把上面的请求存为 `work/request.json`。以下适配器存为 `work/import.py` 即可做纯本地演练。接外部服务时，只替换中间取回成品的逻辑，并保留上游任务编号。该脚本拥有普通进程权限，请先读源码。

```python
import json
import sys
from pathlib import Path

request = json.load(sys.stdin)
media = Path(request["source"])
if not media.is_file():
    raise SystemExit(1)
print(json.dumps({"id": request["id"], "file": str(media)}))
```

```bash
python3 scripts/adapters.py music --adapter work/import.py --request work/request.json --out work/mix-b.wav
python3 scripts/adapters.py music --adapter work/import.py --request work/request.json --out work/mix-b.wav --run
```

第一行仅校验，第二行才执行。外部适配器可能收费，不会自动重试。补镜回来后，用原母带复查事件帧、光向和动作方向，再决定是否替换。
