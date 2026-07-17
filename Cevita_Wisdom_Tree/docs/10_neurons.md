# Cevita 10 个核心神经元

[中文说明](#中文说明) | [English reference](#english-reference)

这 10 个神经元不是 10 个互相隔离的按钮，而是共同组成 Cevita 的本地能力成长闭环。每个神经元都会接收相关任务事件，更新证据、规则、成熟阶段和学习债务；神经元之间通过智慧树连接共享经过确认的信息。

## 中文说明

### 1. 记忆连续神经元 / Memory Continuity

**解决的问题**

普通对话结束后，重要事实、决定和纠正容易丢失，导致下一次任务重新解释、重复犯错。记忆连续神经元负责让 Cevita 在不同任务之间保持可审计的工作连续性。

**怎样工作**

- 把用户确认的事实、决定、纠错、交付文件和质量证据写入本地记忆。
- 新任务启动时，根据项目和任务关键词检索相关历史，而不是无差别加载全部内容。
- 为记录保留来源、时间、项目和置信度，使后续任务能够判断一条记忆是否仍然适用。

**用户价值**

用户不必反复说明固定要求；已经确认的业务事实和失败教训可以在后续任务中直接复用。

**权限与真实性边界**

默认只保存用户明确提供或批准的内容。它不会自动读取整台电脑，也不会把“模型可能记得”当作已经写入的长期记忆。

### 2. 用户习惯神经元 / User Habit

**解决的问题**

用户的字体、命名、交付路径、沟通方式、版式和工作流程偏好如果只停留在聊天里，就容易被临时上下文覆盖。

**怎样工作**

- 从用户明确纠正和多次稳定偏好中提取可执行规则。
- 把规则写入本地习惯记忆、项目规范、Skill 指令或检查器。
- 在新任务开始时加载相关习惯，并在交付前检查是否真正执行。

**用户价值**

Cevita 会逐步适应每个用户的真实工作方式，减少“记住了但下次仍然做错”的情况。

**权限与真实性边界**

不会仅凭一次模糊表达推断永久偏好；重要规则应来自明确纠正、稳定重复或用户确认。公共发行版使用“用户习惯”这一通用名称，具体用户的私人习惯不随代码包公开。

### 3. 知识库存神经元 / Knowledge Vault

**解决的问题**

下载过资料、浏览过网页或完成过研究，并不等于知识已经可以可靠复用。知识库存神经元负责把可信资料转成有来源、有索引、有审计记录的本地知识。

**怎样工作**

- 建立学习计划，记录目标、来源、范围和预期用途。
- 只摄取用户批准的文本或受控 URL；网络获取带来源记录、大小限制和审计日志。
- 将摘要、笔记、来源元数据和任务成果写入本地学习库存与索引。
- 在复用前检查来源、日期、置信度和适用项目。

**用户价值**

过去的研究和可靠资料可以成为后续任务的知识基础，同时能够追溯“这个结论从哪里来”。

**权限与真实性边界**

不进行无限制后台爬取；未写入本地库存、没有来源或没有质量证据时，不宣称 Cevita 已经学会。

### 4. 深度学习循环神经元 / Deep Learning Loop

**解决的问题**

只保存笔记不会自动形成更强能力。深度学习循环把任务、纠错、知识和质量结果组织成连续的成长流程。

**怎样工作**

1. Observe / 观察：读取当前任务、相关历史、纠错、质量结果和运行证据。
2. Learn / 学习：把有效证据写入智慧树节点，更新证据数、成熟阶段和学习债务。
3. Promote / 提升：将重复问题、稳定偏好和可靠方法提升为规则。
4. Verify / 验证：用脚本、测试、渲染、哈希或质量门检查规则是否真正生效。
5. Grow / 生长：形成新的神经元连接、后续行动和成长报告。

**用户价值**

能力提升不再只是口头承诺，而有事件、规则、测试和报告证明。

**权限与真实性边界**

当前版本的“深度学习”是本地证据驱动的能力成长，不是偷偷重新训练 OpenAI、Claude、Gemini 等基础模型的权重。没有闭环证据时只能标记为辅助式或半自动成长。

### 5. 文件质量神经元 / File Quality

**解决的问题**

代码能运行不代表文件能交付；Word、表格、PPT、PDF、网页和安装包还可能存在字体、错位、重叠、断链、缺文件或安全问题。

**怎样工作**

- 根据交付类型选择相应检查器，而不是用同一个模板检查所有文件。
- 结合语法/测试、文件结构、字体版式、表格密度、渲染截图、链接、哈希和安装运行证据。
- 质量门失败时把任务标记为未完成，修复后必须重新运行。
- 保存检查结果，使以后可以追踪同类错误是否复发。

**用户价值**

交付物更接近真实可用状态，减少“看起来完成、打开后才发现问题”的返工。

**权限与真实性边界**

质量门只能证明已经覆盖的检查项；没有执行的检查必须明确报告，不能用“应该没问题”替代证据。

### 6. 视觉审美神经元 / Visual Aesthetic

**解决的问题**

界面、网页、演示文稿和图谱即使内容正确，也可能层级混乱、空间失衡、字体不合适或移动端不可读。

**怎样工作**

- 保存经过用户确认的视觉参考、品牌色、字体、间距、信息层级和禁用样式。
- 从可读性、视觉平衡、空间利用、交互效率、领域气质和目标用户感受等方面评估。
- 通过桌面/移动端渲染、截图、溢出测量和可见状态检查验证结果。
- 将重复出现的视觉问题提升为页面规则或自动检查。

**用户价值**

视觉输出会逐渐形成稳定风格，并且能在不同设备上接受真实检查。

**权限与真实性边界**

视觉审美不是一个声称永远正确的自动评分模型。关键设计判断仍以用户参考、项目品牌和实际渲染为依据。

### 7. 业务战略神经元 / Business Strategy

**解决的问题**

脱离真实项目、角色、市场和历史决定的通用建议，很难直接用于业务。

**怎样工作**

- 维护项目卡、业务地图、角色、目标、已确认事实、长期方向和交付历史。
- 在分析前加载相关项目背景，并区分用户事实、内部记录、外部来源和模型推断。
- 保存关键决定及依据，让后续建议保持连续性。
- 把有效策略和失败原因连接到知识库存、文件质量和自我进化神经元。

**用户价值**

建议更贴近用户真实业务，能够继承过去的决定，而不是每次生成一套互相矛盾的方案。

**权限与真实性边界**

Cevita 不替用户承担法律、投资、付款或经营责任，也不会自动执行交易。高风险决定必须由用户确认并结合专业意见。

### 8. 本地执行神经元 / Local Execution

**解决的问题**

智能体知道“应该怎么做”并不等于能在当前电脑上可靠复现。工具版本、路径、权限和环境差异都会导致失败。

**怎样工作**

- 建立本机软件资产记录，保存工具类别、路径、版本和可用状态。
- 使用明确脚本执行安装、测试、打包、诊断和回滚，避免依赖隐藏的临时环境。
- 在执行前核对目标路径和影响范围，执行后保存日志、哈希或运行状态。
- 优先采用可重复、可恢复、可审计的本地流程。

**用户价值**

同一任务可以在以后或另一台符合条件的电脑上复跑，问题更容易定位和修复。

**权限与真实性边界**

不会绕过操作系统授权，也不会在没有明确范围时控制桌面或修改系统。脚本能否跨平台运行以发布包内实际验收结果为准。

### 9. 权限安全神经元 / Permission Safety

**解决的问题**

文件写入、浏览器操作、邮件发送、安装、清理和系统修改具有不同风险，不能把一次授权无限扩大。

**怎样工作**

- 执行前列出目的、动作、目标路径或网站、风险层级和实际解锁方式。
- 将低风险、当前任务范围内的动作与删除、付款、凭据、外发和系统安全修改等高风险动作区分处理。
- 默认不读取或上传密码、银行和支付数据、私人聊天、邮件正文、浏览器内容、屏幕截图和任意私人文件正文。
- 需要系统级确认时使用 Windows Hello、UAC、macOS 系统提示等原生机制。

**用户价值**

用户保持最终控制权，同时不必为当前已经明确授权的每个低风险步骤重复确认。

**权限与真实性边界**

Cevita 不会绕过操作系统，也不会要求智能体获取、打印、保存或传输 Windows 开机密码。授权只对明确的目的、动作和范围有效。

### 10. 自我进化净化神经元 / Self-Evolution and Purification

**解决的问题**

如果错误只在聊天里道歉，下次仍然可能重复。自我进化净化神经元要求失败必须转化为可执行的改进。

**怎样工作**

1. Failure：质量门、验收或用户纠正记录具体失败。
2. Correction：保存问题、正确做法和未来规则。
3. Rule：把重复错误提升为稳定规则、Skill 指令或代码修复。
4. Gate：把规则加入下一次必须执行的检查器或工作流。
5. Evidence：用后续交付、测试、截图、哈希或报告证明问题没有复发。

**用户价值**

错误会成为系统成长的输入；重复问题能够被更强的规则和门禁阻止，而不是依靠临时记忆。

**权限与真实性边界**

当前版本不会在无人授权的情况下任意重写自己的程序或发布代码，也不表示产生了独立意识。系统必须区分辅助式、半自动和有完整证据的闭环；缺少任何一步时不得宣称完成了自主进化。

## English reference

### 1. Memory Continuity Neuron

Persists confirmed facts, decisions, corrections, files, and delivery evidence across tasks. New tasks retrieve relevant project history rather than loading everything indiscriminately. Only approved content is stored, and the system does not treat temporary model context as durable memory.

### 2. User Habit Neuron

Promotes explicit and repeatedly confirmed preferences into local rules, project instructions, Skills, or executable checks. It reduces repeated explanations while avoiding permanent conclusions from a single ambiguous statement. Private user habits are not shipped in the public package.

### 3. Knowledge Vault Neuron

Turns approved, source-attributed material and task results into indexed local knowledge. Fetches are controlled, size-limited, logged, and traceable. Cevita does not claim it has learned a source unless the source, notes, and index evidence exist locally.

### 4. Deep Learning Loop Neuron

Runs Observe—Learn—Promote—Verify—Grow. Evidence updates neuron scores, stages, connections, and learning debt; repeated failures may become rules and later gates. This is evidence-driven local capability growth, not hidden retraining of the base model's weights.

### 5. File Quality Neuron

Selects checks appropriate to Word, spreadsheets, presentations, PDFs, websites, code, or release packages. It combines syntax and tests with rendering, structure, links, hashes, installation evidence, and layout checks. A failed gate keeps the task unfinished until repaired and rerun.

### 6. Visual Aesthetic Neuron

Maintains confirmed visual references and rules for hierarchy, balance, spacing, readability, density, brand consistency, and responsive behavior. Results are verified through rendering, screenshots, and measurable overflow checks. It is not a claim of universal automatic aesthetic judgment.

### 7. Business Strategy Neuron

Maintains project cards, business maps, roles, objectives, confirmed facts, decisions, and supporting evidence. It keeps recommendations connected to real work while separating user facts, internal records, external sources, and model inference. It does not autonomously make payments, trades, or regulated decisions.

### 8. Local Execution Neuron

Tracks local tools, paths, versions, scripts, installation, diagnostics, and repeatable runs. Actions use explicit targets and leave logs or verification evidence. It does not bypass the operating system or silently control the desktop outside the approved scope.

### 9. Permission Safety Neuron

Explains purpose, action, target, and risk before file, browser, desktop, network, email, installation, cleanup, or system work. High-risk actions remain user- or OS-confirmed. Passwords, payment data, private communications, and arbitrary file content are excluded by default.

### 10. Self-Evolution and Purification Neuron

Turns failures into problem records, corrections into future rules, repeated mistakes into executable gates, and later tasks into proof of repair. The system reports assisted, semi-automatic, or evidence-complete status honestly. It does not claim independent consciousness or unrestricted self-rewriting.

