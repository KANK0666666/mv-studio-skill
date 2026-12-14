# 让智能体找到 Suno

**已有歌曲可以跳过这一页。** 直接用 [下一首试唱](../templates/下一首试唱.html) 选自己的混音或人声。

MCP 是智能体连接外部工具的协议。这里由你使用的客户端负责登录 Suno、列出工具和执行动作。MV Studio 记录你想用哪个连接，并指导智能体验收。下载设置文件不等于登录成功。

## 先填这三项

| 项目 | 值 |
| --- | --- |
| 名称 | `suno`。已有连接用原来的名称 |
| 远程地址 | `https://api.suno.com/mcp` |
| 传输和认证 | Streamable HTTP，OAuth。登录时在 Suno 页面确认 |

双击 [连接设置](../templates/连接设置.html)，音乐选 **Suno 官方 MCP**，选择客户端。将导出的 `mv.config.json` 放到技能根目录。名称只影响智能体寻找哪个连接，不会替你改客户端设置。

已有同名连接时，先检查地址与登录状态。不同应用的授权相互独立。不要复制其他应用的凭据，不要把浏览器登录信息写进配置文件。

## 按客户端连接

### DeepSeek Harness

1. 打开 **插件 → 连接器 → 添加 MCP 服务器**。选择远程服务，填写上表中的名称和地址，认证方式选 OAuth。
2. 保存并启用，点击 **连接**，到 Suno 页面完成授权。再点 **测试连接**，检查能否列出工具。
3. 若从别的客户端导入了远程地址，仍需在当前客户端登录。没有连接器入口的版本，可以先用已有音频，或在支持 OAuth 的 MCP 客户端完成音乐步骤。
4. 打开安装了本技能的工作区，将下方“只读验收”发到同一个会话。

界面与版本有关，参考 [DeepSeek 连接器说明](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/experimental/client-ui-connectors/README.zh.md)。

### Codex

已有 Suno 连接且能调用工具时无需再添加。使用 Codex CLI 时可运行下列命令。

```bash
codex mcp add suno --url https://api.suno.com/mcp
codex mcp login suno
```

登录后重新进入会话，用 `/mcp` 检查。参见 [Codex MCP 文档](https://developers.openai.com/codex/mcp/)。

### Claude Code

```bash
claude mcp add --transport http suno https://api.suno.com/mcp
```

在会话里运行 `/mcp`，选择 Suno 并登录。参见 [Claude Code MCP 文档](https://code.claude.com/docs/en/mcp)。

### 其他客户端

支持远程 HTTP 和 OAuth 的客户端，可在其“添加连接器”页面填入相同地址。若客户端接受 `mcpServers` 格式，执行以下命令取得配置片段。将新条目合并进已有配置，勿覆盖其他连接。

```bash
python3 scripts/connect.py suno --client json
```

该命令只输出片段。`dsh`、`codex`、`claude` 模式分别输出对应步骤。参见 [Suno 官方连接指南](https://help.suno.com/en/articles/14551425) 与 [常见问题](https://help.suno.com/en/articles/14486145)。

## 只读验收

将这句话发给刚才授权的智能体。

> 检查当前会话中的 Suno 连接。先查看可用工具及输入定义，再用只读工具确认账号、用量和本人曲库是否可读。只回复每项成功、缺权限或未找到，不展示账号、余额和歌名。不创建、不下载、不上传、不发布。

智能体应当逐项核对。

- 先看当前客户端有没有暴露工具。部分客户端需要先搜索或加载工具列表。实际名称以当前会话为准，常见功能名有 `account-me`、`account-usage`、`library-search`。
- 能列出工具只说明服务可见。账号和用量可读、曲库请求成功，才算通过对应测试。曲库返回空结果也可能是正常的。
- 401 优先检查登录是否过期，403 检查访问范围。网络超时应单独报告。不要通过创建一首歌测试权限。

## 从创作到剪辑

1. **先写草稿。** 明确主唱、语言、情绪变化、节拍和段落。把需要闭口再张口的那句单独标出来。先给用户看，不发送生成请求。
2. **确认后只发一次。** 核对模型、一次会生成几个版本、积分上限和授权。根据当次工具定义选择自写歌词和风格，或交给 Suno 写歌。保存返回的每个作品编号，按原编号查询状态。失联时先查曲库，不重复下单。
3. **选定一版。** 可以用当前客户端的分析、歌词时间或分轨工具辅助。先核对可用权限与费用，下载、分轨和发布分别判断。平台提供试听链接不代表已经取得音频文件。
4. **回到试唱。** 把获准的本地文件交给 `scripts/adapters.py music`，或直接在试唱页打开。用于演唱的干声必须和成片母带从同一时刻开始。保存来源与版本，勿把临时下载地址写进共享文件。

```bash
python3 scripts/adapters.py music --file work/song.wav --out work/mix.wav
python3 scripts/mv.py prepare work/pilot.json --image work/face.png --song work/mix.wav --out work/S01-a
```

[返回连接指南](connections.md)　·　[回到首页](../README.md)
