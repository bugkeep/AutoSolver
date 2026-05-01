# 使用证明与影响力证明材料 - AutoSolver

## 一、项目基本信息

项目名称：AutoSolver / AutoSolver-Evolve

项目类型：LLM Agent 驱动的自动求解器演化系统

项目目标：针对“配送订单-骑手分配问题”，通过 LLM 生成、修复、评测和筛选 Python 求解器代码，让系统自动从基础贪心算法进化出更高质量的启发式求解器。

本地项目路径：`E:\AutoSolver`

核心技术链路：

- 种子求解器：`seed_solvers/greedy_single.py`、`seed_solvers/greedy_multi.py`、`seed_solvers/local_search.py`
- LLM 生成与修复：`evolve/llm_mutator.py`、`evolve/code_extractor.py`
- 多父本规划：`evolve/planner.py`、`evolve/state.py`
- 沙箱评测：`evolve/sandbox.py`、`evolve/evaluator_pool.py`
- 基线保护：`evolve/baseline_guard.py`
- 实验记录：`results/runs.jsonl`、`results/strategy_notes.md`

## 二、AI / Agent 使用证明

过去 30 天内，我持续使用 AI Agent 辅助完成 AutoSolver 项目的设计、代码审查、Bug 修复和优化迭代。主要工作包括：

1. 扫描并理解整个项目结构，梳理 `autosolver`、`seed_solvers`、`evolve`、`case_generator`、`tests` 等模块职责。
2. 设计并完善 LLM 输出代码提取流程，处理 Markdown、纯文本、截断输出、缺少 `solve()` 等异常情况。
3. 修复大规模用例评测中的 sandbox 输出截断问题。
4. 引入多算法父本池思路，避免系统只围绕单一贪心父本做局部优化。
5. 增加 `exact_small` 小规模 oracle，对小用例提供更强对照。
6. 通过 LLM 生成改进求解器 `generated_solvers/solver_0011.py`，显著降低大规模用例总分。
7. 持续运行自动化测试验证项目稳定性。

当前全量测试结果：

```text
python -m pytest -q
148 passed in 11.33s
```

## 三、影响力与实际效果

在大规模配送分配用例中，项目验证了 LLM Agent 对算法优化的实际帮助。

测试规模：

- 5,000 个订单
- 10,000 个骑手
- 100,000 条 order-rider pair_scores
- 输入文件约 7.8 MB

种子贪心基线表现：

```text
greedy_single / greedy_multi
accepted = 5000 / 5000
total_score = 84880.9
```

LLM 生成求解器表现：

```text
generated_solvers.solver_0011
accepted = 5000 / 5000
total_score = 37007.8
elapsed ~= 0.45s
```

实际提升：

```text
总分从 84880.9 降至 37007.8，约降低 56%
订单分配率保持 100%
```

LLM 自动选择出的有效策略：

- 优先处理可选骑手更少的订单
- 对每个订单选择当前可用的最低分骑手
- 使用直接替换和两两交换继续降低总分
- 保持时间预算感知，接近 deadline 时自动退出

这说明该项目不是简单调用 AI 生成代码，而是形成了完整的 Agent 工作流：生成、提取、编译、沙箱运行、验证、评分、基线保护、反思、再迭代。

## 四、证明文件

claude是采用cli终端使用：![e9a2513e-d38d-4e49-b470-f9c129dce325](file:///C:/Users/wzy/Pictures/Typedown/e9a2513e-d38d-4e49-b470-f9c129dce325.png)

codex一般作为测试而存在：![1bf805f2-eb4f-4502-9cef-353060d86cb7](file:///C:/Users/wzy/Pictures/Typedown/1bf805f2-eb4f-4502-9cef-353060d86cb7.png)

### 1. 项目启动截图

![AutoSolver 项目启动截图](proof_assets/01_project_run.png)

### 2. 自动化测试通过截图

![自动化测试通过截图](proof_assets/02_tests_passed.png)

### 3. LLM Agent 优化效果截图

![LLM Agent 优化效果截图](proof_assets/03_impact_result.png)

### 4. 单次求解输出截图

![单次求解输出截图](proof_assets/04_solve_output.png)

## 五、说明文案

本人过去 30 天持续使用 AI Agent 开发 AutoSolver-Evolve 项目。该项目是一个面向配送订单-骑手分配问题的 LLM 驱动自动求解器演化系统，支持由 AI 生成 solver 代码，并通过本地编译检查、沙箱运行、约束验证、评分器、基线保护和反思模块自动筛选高质量候选解。

在一次 5,000 订单、10,000 骑手、100,000 pair_scores 的大规模测试中，初始贪心基线在 100% 分配订单的情况下 total_score 为 84880.9。经过 LLM Agent 生成改进求解器后，`generated_solvers.solver_0011` 将 total_score 降至 37007.8，约降低 56%，同时保持 5000/5000 订单全部分配，求解耗时约 0.45 秒。

项目还完成了 LLM 输出规范化、代码提取、截断检测、sandbox 输出截断修复、多算法父本池、小规模 exact oracle 等工程优化。目前项目自动化测试结果为 `148 passed in 11.33s`。该项目体现了本人对 AI 编程 Agent 的高频、真实、复杂工程使用，且具备明确的算法优化效果和可复现实验记录。

# 
