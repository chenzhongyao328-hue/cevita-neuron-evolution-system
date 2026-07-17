# External Test Feedback / 外部测试反馈说明

测试者解压后按顺序运行：

1. `START_HERE.bat`
2. `Run_Cevita_Tester_Acceptance.bat`
3. 如需复核完整包，再运行 `Run_Cevita_Full_Acceptance.bat`

运行后把以下文件发回：

- `runtime/tester_feedback/tester_acceptance_*.json`
- `runtime/tester_feedback/tester_acceptance_*.md`
- 如果终端出现失败，再发失败截图。

反馈报告会检查：

- Python 环境。
- 10 神经元智慧树运行。
- 图谱导出。
- 10 张神经元卡片。
- Cevita 核心源码快照。
- 脱敏运行证据快照。
- 旧实验方向残留扫描。
- 质量门结果。

本反馈流程只在本机生成本地报告，不自动上传网络。
