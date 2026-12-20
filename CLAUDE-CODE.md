# Cevita 智慧树 · Claude Code

[中文](#中文) / [English](#english)

## 中文

从 Cevita 的公开 GitHub 插件源免费安装。需要支持插件的 Claude Code、Git 和本地 Python 3.10 或更高版本。组织管理的设备还需允许该插件源。

在终端依次运行以下两行。已经添加过这个插件源的用户可以跳过第一行。

```sh
claude plugin marketplace add chenzhongyao328-hue/cevita-neuron-evolution-system
claude plugin install cevita-tree@cevita-public
```

运行 `claude plugin list` 确认插件已启用。打开新的 Claude Code 会话，输入下面的示例。首次使用时，项目里还没有历史记录。

```text
/cevita-tree:wisdom-tree 在演示项目里记下这项检查，报价有效期为 14 天，依据是报价规范第 2 版。
/cevita-tree:wisdom-tree 查看演示项目，按销售工作流程列出待核对事项，生成智慧树。
```

助手可以记录要求和检查结果。实际核对报价后再确认是否通过。再次修改要求会让原有验证失效。

项目记录保存在当前用户的 `~/.cevita-tree` 明文数据库中。若 Codex 和 Claude Code 使用同一目录及项目名，两者可读到相同记录。宿主助手可能处理输入和工具输出，请勿录入敏感资料。[隐私说明](plugins/cevita-tree/PRIVACY.md)

[更新插件](#updates) · [插件功能与离线演示](plugins/cevita-tree/README.md#中文)

## English

Install from Cevita’s free public GitHub marketplace. You need Claude Code with plugin support, Git and local Python 3.10 or later. Managed devices may restrict third-party marketplaces.

Run the two shell commands below. Skip the first if the marketplace is already registered.

```sh
claude plugin marketplace add chenzhongyao328-hue/cevita-neuron-evolution-system
claude plugin install cevita-tree@cevita-public
```

Run `claude plugin list` to confirm the plugin is enabled. Start a new Claude Code session and try the following prompts. A new project starts with no records.

```text
/cevita-tree:wisdom-tree Save a check for project demo. Quotes must be valid for 14 days under quote policy v2.
/cevita-tree:wisdom-tree Review pending sales checks for project demo and generate its Wisdom Tree.
```

Verify the actual quote before recording a pass. Changing the rule invalidates the old result.

The local database under `~/.cevita-tree` is unencrypted. Codex and Claude Code share records when they use the same directory and project name. Your assistant may process inputs and tool results. Keep sensitive data out. [Privacy](plugins/cevita-tree/PRIVACY.md) · [Features and offline tour](plugins/cevita-tree/README.md#english)

## Updates

在终端运行以下命令更新插件，然后开启新会话。Run these commands in a terminal and start a new session.

```sh
claude plugin marketplace update cevita-public
claude plugin update cevita-tree@cevita-public
```

[Claude Code 插件安装说明 / Installation guide](https://code.claude.com/docs/en/plugins/install) · [Skills](https://code.claude.com/docs/en/skills) · [Apache 2.0](LICENSE)

chenzhongyao328-hue · chenzhongyao328-hue@users.noreply.github.com
