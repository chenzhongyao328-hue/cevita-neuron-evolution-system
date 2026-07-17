# Cevita / 能力进化体智慧树完整测试包

版本：`v0.5.0`

这是 `Cevita / 能力进化体` 的智慧树 10 神经元完整测试包，用于验证本地智慧树、深度学习循环、规则提升、自我进化净化报告、核心源码快照和外发验收。

## 先运行

双击：

```text
START_HERE.bat
```

`START_HERE.bat` 会先在本机生成 `runtime\exports\cevita_wisdom_tree.html`，然后自动用默认浏览器打开本地智慧树动态效果页。页面顶部有 `查看效果` 按钮，点击后显示本机能力进化体数据仪表盘。

v0.5.0 的首页视觉基准来自 `timewitnessapp.online` 当前部署的官网 CSS/JS/数据/树图；在不改动主席确认的主视觉、字体、颜色和三栏比例前提下，新增跨平台下载中心、版本清单、SHA256 校验、Web/PWA 入口和移动端防重叠保护。

或在命令行运行：

```powershell
python .\cevita_wisdom_tree.py evolve --seed --cycles 3
python .\cevita_wisdom_tree.py open
python .\self_check.py
```

## 包内内容

- `cevita_wisdom_tree.py`：10 神经元智慧树核心。
- `data\seed_events.jsonl`：种子事件。
- `docs\`：10 神经元、深度学习循环、自我进化协议和包范围说明。
- `assets\source_snapshot\`：筛选后的 Cevita 核心源码、插件、安装工具快照。
- `assets\snapshots\`：脱敏运行证据快照、哈希、计数和结构摘要。
- `assets\visuals\`：10 神经元智慧树高清图、SVG 图、10 张神经元卡片和 Cevita 可视化参考图。
- `assets\official_site\`：`timewitnessapp.online` 官网部署包资产，用于保持原官网字体、颜色、动效和中间智慧树布局。
- `quality_gate.py`：源树与压缩包质量门。
- `full_acceptance_test.py`：从 zip 解压、运行、导出、复核并生成验收报告。
- `tester_acceptance.py`：别人电脑上生成本地测试反馈报告。
- `Run_Cevita_Tester_Acceptance.bat`：测试者一键运行反馈闭环。
- `Open_Cevita_Wisdom_Tree.bat`：一键生成并打开本地智慧树网页版。
- `runtime\exports\cevita_wisdom_tree.html`：全屏动态智慧树效果页，包含自动旋转节点、中心智慧树参考图和 `查看效果` 仪表盘。

## 本地数据边界

智慧树网页版来自当前电脑解压目录下的 `runtime\wisdom_tree_state.json`、`runtime\exports\cevita_wisdom_tree_graph.json`、包内种子事件和已经打包的脱敏证据摘要。它是本机运行生成的本地页面，不会上传数据，也不会自动扫描整台电脑的私人文件。

## 10 个核心神经元

1. 记忆连续神经元
2. 主席习惯神经元
3. 知识库存神经元
4. 深度学习循环神经元
5. 文件质量神经元
6. 视觉审美神经元
7. 业务战略神经元
8. 本地执行神经元
9. 权限安全神经元
10. 自我进化净化神经元

## 外发验收

开发者发包前运行：

```powershell
python .\quality_gate.py --source-tree --require-package
python .\full_acceptance_test.py
python .\tester_acceptance.py
```

验收会检查压缩包体积、包内资产、核心源码快照、10 张神经元卡片、10 神经元、智慧树学习循环、导出图谱、品牌身份、旧实验路线残留、解压后自检、测试者反馈报告和报告证据。全部通过后，验收报告中的完成度才是 `100%`。
