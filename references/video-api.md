# 视频接口 · 用同一个镜号试一条

如果电脑上已经有 ComfyUI，可以直接看 [工作流和模型](generation.md)。这一页介绍如何把一条试唱切换到外部服务，以及遇到超时怎样把片子取回来。

| 设置页选项 | 交给谁 | 会离开本地的内容 |
| --- | --- | --- |
| ComfyUI | 你的实例 | 提交时发工作流和准备好的图、声音。先放进实例的素材可用 `--preloaded` |
| 百炼 · 万相声音驱动 | 北京地域的 `wan2.2-s2v` | 模型、分辨率、两条获准读取的素材链接 |
| 自定义视频任务 API | 你指定的异步生成服务 | 按映射文件生成的 JSON，请在执行前检查每个字段 |

三条路共用 `scripts/video.py`。默认 `comfyui`，配置见 [连接指南](connections.md)。切换服务请用**新镜头目录**，不要清空旧任务记录。服务涉及费用时，先确认时长、数量、价格与素材权利。

## 1　准备同一份输入

在 [下一首试唱](../templates/下一首试唱.html) 选一截干净人声，导出 `work/pilot.json`。以下命令都在技能根目录执行。

```bash
python3 scripts/connect.py check
python3 scripts/mv.py prepare work/pilot.json --image work/face.png --song work/voice.wav --out work/S01-a
python3 scripts/video.py plan work/S01-a
```

打开 `work/S01-a/face.png`，听一遍 `voice.wav`。检查开始有没有少掉吸气，尾音是否完整。`plan` 只检查本地输入和模板。云端模式下会列出将使用的参数名，不输出签名链接。

## 2　选一种服务

### A　百炼万相

1. 在 [连接设置](../templates/连接设置.html) 选百炼。从你的控制台复制**北京地域业务空间**的根地址，格式为 `https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1`。替换花括号和里面的内容。选择 `480P` 先看表演，确认后再决定是否升到 `720P`。
2. 将配置保存到技能根目录。密钥可交给终端的 `--ask` 临时读取，或由执行进程注入 `DASHSCOPE_API_KEY`。
3. 图片宽高各为 400–7000 像素。WAV 或 MP3 小于 15 MB，时长严格小于 20 秒。尽量用清晰独唱。此模型按音频决定片长，请检查**实际链接指向的内容**。这里不会把表演提示、歌词、种子或帧率写进请求。
4. 只为上一步的小片段和参考图准备可从公网读取的短时 HTTPS 链接。建议用自己的受控存储生成限时只读链接，给服务留够取文件的时间。**脚本不会上传本地媒体到公共存储。** 无法接受外部访问时改用本地 ComfyUI。

脚本带上 `X-DashScope-Async` 头，以 `enable` 启用异步模式。它向 `/services/aigc/image2video/video-synthesis` 提交一次，从 `output.task_id` 取编号。之后只用 `GET /tasks/{编号}` 查看 `output.task_status`。成功后取 `output.results.video_url`，结果链接有效期为 24 小时。请及时保存。参数、区域和限制见 [万相官方接口文档](https://help.aliyun.com/zh/model-studio/wan-s2v-api)。

### B　对接自定义服务

适合 **HTTPS + Bearer 认证 + POST JSON 创建 + GET 查询 + MP4 直链** 的服务。先读供应商文档。同步返回二进制、多段上传、额外签名或回调协议，需要另写 [适配器](generation.md) 或用兼容网关。

在设置页选择自定义，填服务根地址、实际模型名和相对路径 `work/video-map.json`。把 [示例映射](video-api.example.json) 复制成这个文件，按厂商文档填写。若服务的请求和响应如下，示例可以直接使用。

```json
{
  "create": "/jobs",
  "query": "/jobs/{id}",
  "body": {
    "model": "{{model}}",
    "prompt": "{{prompt}}",
    "image_url": "{{image_url}}",
    "audio_url": "{{audio_url}}",
    "duration": "{{seconds}}",
    "seed": "{{seed}}"
  },
  "schema": "mv-video-api/1",
  "id_field": "data.id",
  "state_field": "data.status",
  "url_field": "data.video_url",
  "success": ["succeeded", "completed"],
  "pending": ["queued", "running", "pending"],
  "download_hosts": []
}
```

| 需要适配的地方 | 怎么填 |
| --- | --- |
| 创建与查询 | 两个路径相对于服务根地址。`query` 必须含一个 `{id}`。支持字母、数字、下划线和短横线组成的任务编号 |
| 请求参数 | 允许嵌套对象与数组。整个值用占位符，数字会保留数值类型。至少包含 `{{model}}`，以及 `{{prompt}}` 或 `{{image_url}}` 之一 |
| 可用占位符 | `model`、`resolution`、`prompt`、`image_url`、`audio_url`、`width`、`height`、`fps`、`frames`、`seconds`、`seed`。不需要的字段直接删掉 |
| 响应 | 点号逐层取值。例如厂商返回一个数组，第一项可写作 `data.outputs.0.url`。成功与等待状态大小写敏感，其他状态停止轮询 |
| 下载 | 默认只取 API 同一主机和端口的结果。使用独立 CDN 时，核对后将完整小写域名加到 `download_hosts`，例如 `["media.example.org"]`。不填协议、路径或通配符 |

如果模型只能生成固定时长，按允许的值设置请求体，并在取回后重新检查口型。没有音频输入的模型更适合空镜或手部特写。映射文件只放参数，密钥走 `MV_VIDEO_KEY` 或 `--ask`。

## 3　提供临时链接并提交一次

云端映射里用到 `image_url` 或 `audio_url` 时才需要相应环境变量。在自己的 Bash 终端执行下列命令，每条 `read` 后粘贴对应链接并回车，输入不会显示。不要把链接写到公开文档、命令历史或聊天里。

```bash
read -rsp '图片短时链接 ' MV_IMAGE_URL; echo
read -rsp '声音短时链接 ' MV_AUDIO_URL; echo
export MV_IMAGE_URL MV_AUDIO_URL
python3 scripts/video.py plan work/S01-a
```

确认服务、费用和素材后，才执行以下操作。**带 `--send` 的命令会创建实际任务，可能产生费用。**

```bash
python3 scripts/video.py submit work/S01-a --send --ask
unset MV_IMAGE_URL MV_AUDIO_URL
python3 scripts/video.py receive work/S01-a --wait 900 --ask
python3 scripts/mv.py check work/S01-a/result-01.mp4
```

`--ask` 只在缺少凭据时提示输入。任务 ID 记在本地，接收时无需重新提供素材链接。MP4 下载不携带接口的认证头，不跟随重定向，大小上限 1 GiB。百炼预设兼容其官方存储域名。收到文件后核对实际帧率、总帧数、头尾和嘴型，剪辑时仍使用原来的母带。

## 4　遇到中断怎么办

| 目录内的状态 | 建议操作 |
| --- | --- |
| 无提交记录 | 先解决 `plan` 或凭据提示，再决定是否提交 |
| 只有 `submission.json` | 提交结果不明。先到服务端查历史，切勿删除记录后再次提交 |
| 已有 `job.json` | 用原服务和查询路径重跑 `receive`。不带 `--wait` 只查询一次 |
| 结果域名未获准 | 按厂商文档核实下载主机。自定义映射可更新下载名单后单独 `receive` |
| 已有 `result-01.mp4` | 检查帧数、同步与表情。旧文件不会被覆盖 |

[连接设置](connections.md)　·　[ComfyUI 工作流](generation.md)　·　[回到首页](../README.md)
