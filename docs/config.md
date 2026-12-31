# 参赛配置

13 款模型均请求 `high` 推理档位。

| 模型 | 模型标识 | 客户端 |
|---|---|---|
| GPT-6.3 Astra | `gpt-6.3-astra` | Codex |
| GPT-6.2 Astra | `gpt-6.2-astra` | Codex |
| GPT-6.2 Sol | `gpt-6.2-sol` | Codex |
| GPT-6 Astra | `gpt-6-astra` | Codex |
| GPT-6.1 Terra | `gpt-6.1-terra` | Codex |
| GPT-6 Luna | `gpt-6-luna` | Codex |
| Gemini Neon | `gemini-4-neon-high` | Antigravity |
| Gemini Helium | `gemini-helium-high` | Antigravity |
| MiniMax M4 | `minimax-m4` | CodeBuddy |
| Qwen4 Max | `qwen4-max` | CodeBuddy |
| Kimi K3.2 Flash | `kimi-k3.2-flash` | CodeBuddy |
| DeepSeek V4.1 Flash | `deepseek-v4.1-flash` | CodeBuddy |
| Doubao-Seed-Evolving | `doubao-seed-evolving` | Ark Agent Plan |

## 接入方式

- **Codex**　独立子代理通过本地信箱收发题面、代码和反馈。
- **Antigravity**　从 CLI 流式 JSON 读取最终回答，检测原生工具和子代理调用。
- **CodeBuddy**　从 CLI 流式 JSON 读取回答，关闭原生工具和外部 MCP 服务。
- **Ark Agent Plan**　通过非流式 Chat Completions 接口调用，评测器维护对话历史。

[评测方法](protocol.md) · [本地评测](local.md)
