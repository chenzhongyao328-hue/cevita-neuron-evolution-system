# Cevita · 能力进化体 0.7.1

[中文](#中文) / [English](#english)

## 中文

**让下一次任务用上这一次的经验。** 例如，客户把报价有效期从 30 天改成 14 天。把这条纠正存进对应项目，下次准备报价时，助手就能先提醒核对有效期。旧版报价通过过检查，也不能代替对新版的核对。

### 先看智慧树

下载并解压后，双击 `skills/wisdom-tree/Wisdom-Tree.html`。无需账号或网络。选择销售、教师、设计师、开发者、项目经理或研究人员，点击树上的十个节点查看用法。这个页面是演示，生成自己的统计树需要运行下方的本地工具。

### 安装到桌面助手

使用 Claude Code 时，请按 [Claude Code 安装指南](https://github.com/chenzhongyao328-hue/cevita-neuron-evolution-system/blob/main/CLAUDE-CODE.md) 操作。两个助手使用同一数据目录和项目名时会共享该项目的记录。

#### Codex

需要支持本地插件的 Codex、Git 和 Python 3.10 或更高版本。在终端运行以下两行，再开启新会话。

```sh
codex plugin marketplace add chenzhongyao328-hue/cevita-neuron-evolution-system
codex plugin add cevita-tree@cevita-public
```

试着说：“用 Cevita 看看报价项目还有哪些纠正没验证。按销售的工作流程，先提醒我最容易遗漏的事项。”

### 不安装插件也能试用

在解压后的插件目录运行下列命令。第一条把确认过的要求存为检查项，第二条列出销售场景下建议优先复查的内容，第三条生成一份只含数量的本地智慧树快照。

```sh
python skills/wisdom-tree/tree.py save demo expiry "报价有效期为14天" --branch 10 --source "报价规范第2版"
python skills/wisdom-tree/tree.py plan demo --role sales
python skills/wisdom-tree/tree.py tree demo
```

核对实际成品后，用 `verify demo expiry 版本号 pass "验收依据"` 记录实测结果。版本号取自 `plan` 返回的 `revision`。如果不符合要求，改用 `fail` 并填写原因。重新保存修改过的规则会自动作废旧验收结果。执行 `plan demo --all` 可查看项目全部笔记。

### 它怎样进化

- **学习知识**　经你同意后，按项目保存知识摘要、来源、习惯和决定。没有来源的内容无法写入。
- **提前考虑**　按职业提供检查建议，优先列出失败项、待验证项，再结合任务关键词查找笔记。
- **更新规则**　同一个项目和条目使用最新内容。重复输入相同要求不会增加成长记录。练习次数和打开次数不计作成功。
- **升级软件**　从 GitHub 安装后，按需运行下方命令刷新插件源并更新安装，再开启新会话。软件不会自行改写模型权重或静默安装代码。

```sh
codex plugin marketplace upgrade cevita-public
codex plugin add cevita-tree@cevita-public
```

### 数据与权限

本地工具只处理目前输入的内容，不扫描个人文件。记录以明文 SQLite 形式存放在用户主目录的 `.cevita-tree` 下。请勿录入密码、密钥或隐私资料。调用助手时，命令输入和返回结果可能进入会话。历史记录不构成执行授权。详见[隐私说明](PRIVACY.md)。

## English

**Carry lessons from one task into the next.** If a client changes a quote’s validity from 30 to 14 days, save that requirement in its own project. Cevita flags the new check on your next quote. Earlier sign-off expires when the requirement changes.

Open `skills/wisdom-tree/Wisdom-Tree.html` in a browser for a free offline tour. Choose Sales, Teaching, Design, Development, Management or Research. Explore ten branches from project memory to verified corrections.

For Claude Code, follow the [Claude Code guide](https://github.com/chenzhongyao328-hue/cevita-neuron-evolution-system/blob/main/CLAUDE-CODE.md#english). Both hosts can access the same project if they share its data directory. For Codex, run the two Codex commands above with Git and Python 3.10+ available. Start a new conversation and ask “Use Cevita to review outstanding checks for my quote project.” A desktop host with local execution is required for persistent memory. No extra Python packages are needed.

For standalone use, open a terminal in the extracted plugin folder.

```sh
python skills/wisdom-tree/tree.py save quote expiry "Valid for 14 days" --branch 10 --source "Quote policy v2"
python skills/wisdom-tree/tree.py plan quote --role sales
python skills/wisdom-tree/tree.py tree quote
```

Use the revision returned by plan. After inspecting the actual quote, run `python skills/wisdom-tree/tree.py verify quote expiry REVISION pass "observed evidence"`, substituting the revision number and real evidence. Use fail for an unmet requirement. Regenerate the tree to refresh the local counts. The assistant or user performs the test. Software updates require the marketplace upgrade and plugin add commands above. Model weights remain unchanged.

The tool uses an unencrypted local SQLite database under `~/.cevita-tree`. Never enter sensitive data. Commands and results can be visible to the host assistant. [Privacy](PRIVACY.md) · [Apache 2.0](LICENSE)

**chenzhongyao328-hue** · chenzhongyao328-hue@users.noreply.github.com · [GitHub Issues](https://github.com/chenzhongyao328-hue/cevita-neuron-evolution-system/issues)
