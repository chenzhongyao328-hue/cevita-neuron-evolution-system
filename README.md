# Cevita 能力进化体

[中文](README.md) / [English](README.en.md)

**让助手记住上次的决定，在下一次动手前提醒你容易漏掉的事。**

[免费下载智慧树插件 0.7.1](https://github.com/chenzhongyao328-hue/cevita-neuron-evolution-system/raw/main/downloads/Cevita-Tree-0.7.1.zip) · [安装与使用](plugins/cevita-tree/README.md) · [隐私说明](plugins/cevita-tree/PRIVACY.md) · [校验值](downloads/Cevita-Tree-0.7.1.sha256)

发布者 **chenzhongyao328-hue** · chenzhongyao328-hue@users.noreply.github.com

![Cevita 十项能力交互智慧树](downloads/tree-zh.jpg)

## 新版怎样帮你省时间

假设客户把报价有效期从 30 天改成了 14 天。你只需告诉助手一次，把要求记在这个项目下。下次准备报价时，它会优先提醒你复查有效期。若规则再次改变，旧的验证结果自动失效。

- **自己积累知识**　把你同意保存的知识摘要和来源放在一起。下次按项目、职业和任务关键词查找。
- **提前想到遗漏**　优先提醒上次失败或尚未完成的检查。销售可以复查报价，教师可以复习易错点，设计师可以复查小屏可读性。
- **从纠正中进化**　开发者把缺陷变成回归检查，项目经理复查待办事项，研究人员追踪资料版本。实际复测后再记录是否通过。
- **更新有边界**　项目规则随新纠正更新。软件版本可由用户通过插件源升级，模型权重不会改变。

解压后双击 `skills/wisdom-tree/Wisdom-Tree.html` 即可浏览六种职业和十项能力。要在桌面助手中保存并调用本地记忆，请安装 Git、Python 3.10+ 和支持插件的 Codex 或 Claude Code。任选对应的两条命令即可。

**Codex**

```sh
codex plugin marketplace add chenzhongyao328-hue/cevita-neuron-evolution-system
codex plugin add cevita-tree@cevita-public
```

**[Claude Code 安装与更新](CLAUDE-CODE.md)**

```sh
claude plugin marketplace add chenzhongyao328-hue/cevita-neuron-evolution-system
claude plugin install cevita-tree@cevita-public
```

新会话试用：“用 Cevita 帮我看一下报价项目里上次没通过的检查，建议今天先做什么。”

本地记录使用明文数据库，请勿保存敏感信息。插件本身没有上传功能，助手可能处理命令及返回内容。GitHub 可直接安装，公共目录的上架状态以官方审核结果为准。

## 早期完整工具包与技术参考

以下内容介绍旧版 Core 0.3.25、六个技能、MCP 服务和 0.5.0 智慧树。它们单独提供，不需要安装这些工具即可使用上面的 0.7.1 插件。

## 10 个核心功能

| # | 核心神经元 | 用户能得到什么 |
|---|---|---|
| 1 | 记忆连续 | 保存跨任务事实、决定、纠正和交付证据；下次任务先加载相关历史，减少重复说明和重复犯错。 |
| 2 | 用户习惯 | 把稳定偏好从聊天内容提升为本地规则；重复纠正可以进一步升级为脚本或质量检查。 |
| 3 | 知识库存 | 将经过批准且带来源的资料、笔记和任务成果写入本地学习库存；没有来源和索引证据时不宣称“已经学会”。 |
| 4 | 深度学习循环 | 按“观察—学习—提升—验证—再生长”运行本地能力成长；成长分数来自报告和证据，不来自口头自评。 |
| 5 | 文件质量 | 在交付 Word、表格、PPT、PDF、网页、代码包等内容前运行相应门禁；失败就修复并重跑。 |
| 6 | 视觉审美 | 累积排版、信息层级、空间利用、可读性和视觉一致性规则，并通过渲染或截图验证，而不是只看源码。 |
| 7 | 业务战略 | 维护项目、业务地图、市场背景和长期决策依据，让建议连接真实项目和已确认事实。 |
| 8 | 本地执行 | 管理本机工具、路径、脚本、安装和可重复运行流程；记录执行证据，不依赖隐藏环境。 |
| 9 | 权限安全 | 执行文件、浏览器、桌面、网络或系统动作前说明目的、范围和风险；高风险动作仍由用户或操作系统确认。 |
| 10 | 自我进化净化 | 把失败记录为问题，把纠正变成未来规则，把重复错误升级成检查器，再用下一次交付验证是否真正解决。 |

完整说明：[10 个核心神经元：机制、价值与边界](Cevita_Wisdom_Tree/docs/10_neurons.md)

## 产品组成

- `cevita_core/`：本地记忆、学习库存、权限、质量门、生命内核、问题闭环、清理审计和 MCP 服务。
- `plugins/cevita/`：Codex Plugin、MCP 配置、安装与诊断脚本。
- `plugins/cevita/skills/`：6 个可独立识别的 Agent Skills。
- `Cevita_Wisdom_Tree/`：10 神经元智慧树、可视化、验收脚本和本地进化循环。
- `install.py`、`install_for_testers.ps1`、`install_for_testers.sh`：Windows、macOS 和 Linux 安装入口。

## 6 个 Agent Skills

1. `cevita-orchestrator`：先判断任务类型，再路由到正确的 Cevita 工作流。
2. `cevita-startup`：任务开始时加载记忆、项目上下文、纠错和安全规则。
3. `cleanup-steward`：审计生成缓存和磁盘压力，默认只报告，不擅自删除用户文件。
4. `lesson-capture`：把用户纠正转换成问题、规则、记忆和后续验证要求。
5. `project-memory`：检索并维护项目事实、决定、文件和交付证据。
6. `quality-gate`：在最终交付前执行适合当前文件或动作的硬检查。

## 快速安装

要求：Python `3.10+`。

Windows：

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
.\install_for_testers.ps1
```

macOS / Linux：

```bash
bash ./install_for_testers.sh
```

跨平台 Python 入口：

```bash
python install.py
```

安装程序会建立本机私有运行目录、安装 Cevita Core、生成当前电脑适用的 MCP 配置并执行自检。用户可以自定义安装路径。

## 运行智慧树

Windows 用户可进入 `Cevita_Wisdom_Tree` 并双击 `START_HERE.bat`。

也可以运行：

```bash
cd Cevita_Wisdom_Tree
python cevita_wisdom_tree.py evolve --seed --cycles 3
python cevita_wisdom_tree.py open
python self_check.py
```

生成的智慧树页面读取当前解压目录中的本地状态和包内脱敏种子，不会自动上传数据。

## MCP 工具

Cevita 通过 `cevita.mcp_server` 提供本地 MCP 服务，覆盖启动上下文、记忆搜索、纠错学习、权限预检、学习库存、软件资产、质量门、生命内核、问题闭环、隐私状态、智慧树导出和清理审计等功能。

完整工具清单见 [Plugin README](plugins/cevita/README.md)。

## 验证

```bash
python -m compileall cevita_core/cevita Cevita_Wisdom_Tree
python cevita_core/tests/run_all_tests.py
python Cevita_Wisdom_Tree/self_check.py
```

智慧树完整发布包还包含独立质量门和外部测试者验收脚本。

## 隐私与权限边界

- 默认本地保存；后台上传策略关闭。
- 默认只处理元数据和用户明确批准的文本或路径。
- 不绕过 Windows、macOS、Linux 或应用自身的权限系统。
- 不要求智能体收集、显示、记录或传输 Windows 开机密码。
- 对外分享、发布、删除、付款、凭据和高风险系统修改仍需要明确授权。
- 公开仓库不包含用户的原始私人记忆正文。

## 下载

| 使用场景 | 下载 | 说明 |
|---|---|---|
| Windows / 跨平台测试版 | [下载 ZIP](downloads/Cevita_tester_0.3.25-cross-platform-release.20260716_20260717.zip) | 包含 Cevita Core、Codex Plugin、6 个 Skills、安装器和测试工具，适合 Windows 用户及跨平台测试。 |
| macOS / Linux | [下载 TAR.GZ](downloads/Cevita_macOS_Linux_0.3.25_20260717.tar.gz) | 使用 Unix 目录与权限结构打包，包含 shell 安装入口。 |
| 十大神经元完整智慧树 | [下载 ZIP](downloads/Cevita_Wisdom_Tree_10Neurons_v0.5.0_20260717_GitHub-r1.zip) | 包含智慧树源代码、可视化、10 个神经元模型、质量门、验收脚本与脱敏种子。 |
| 完整性校验 | [SHA-256](downloads/SHA256SUMS_20260717.txt) | 安装前核对下载文件是否完整、是否被意外改动。 |

三个软件包及校验文件也会列入 GitHub Release。详细的选择、安装与验证方法见 [下载中心](downloads/README.md)。

## 许可证

本公开仓库采用 [Apache License 2.0](LICENSE)。许可证只覆盖本仓库中明确发布的代码与材料，不授予第三方商标或用户私人数据的权利。
