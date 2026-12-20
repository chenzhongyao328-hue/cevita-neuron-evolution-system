# Cevita Wisdom Tree · 隐私说明 / Privacy

chenzhongyao328-hue · 2026-12-20 · [GitHub Issues](https://github.com/chenzhongyao328-hue/cevita-neuron-evolution-system/issues)

本插件的本地工具没有遥测和上传功能，不扫描聊天记录或个人文件。它在用户主目录的 `.cevita-tree` 中使用未加密的 SQLite 数据库，保存输入的项目名、键、摘要、来源、时间、分支、版本、检查状态和验证依据。设置 CEVITA_TREE_HOME 可以更改目录。导出的 HTML 只显示分支统计数字。不同项目按名称区分，共用同一操作系统账号的人可能访问数据。

使用 `python skills/wisdom-tree/tree.py forget PROJECT KEY REVISION` 移除指定条目。记录保留到你更新或移除它为止。导出快照和备份由你单独管理。使用同一系统账号、数据目录及项目名的桌面助手可访问相同记录。请勿向工具提交敏感内容。宿主助手可能处理输入、工具输出和会话内容，安装及升级由宿主与 GitHub 处理。提交公开问题前请先去除私人信息。

The local tool has no telemetry, uploads or chat and file scanning. It stores the supplied project, key, summary, source, timestamp, branch, revision, check status and evidence in plain SQLite under `~/.cevita-tree` or CEVITA_TREE_HOME. HTML snapshots include branch counts only. Project names separate records within one account. They do not provide access control.

Use the forget command above to remove an entry. Records remain until replaced or removed. Snapshots and backups remain until their owner deletes them. Desktop assistants using the same account, storage directory and project name share these records. Keep sensitive material out of commands and issues. The host assistant may process prompts and tool results. GitHub and the host handle installation and software updates.
