"""
演化控制器。

编排完整的 AlphaEvolve 循环：

seed solver → 选择 parent → 构造 prompt → 调用 LLM
→ 生成 solver 代码 → 提取/保存/应用 → sandbox 编译运行
→ evaluator_pool 打分 → baseline_guard 判断 → database 记录
→ reflector 总结经验 → planner 决定下一轮
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from evolve.artifact_manager import (
    append_strategy_note,
    save_prompt,
    write_log,
)
from evolve.baseline_guard import check as guard_check
from evolve.budget import Budget
from evolve.code_extractor import ErrorType, extract_solver_code, is_valid_solver_code
from evolve.database import record_solver, save_state
from evolve.diff_applier import read_solver, save_solver
from evolve.evaluator_pool import (
    aggregate_results,
    evaluate_solver_code_batch,
)
from evolve.llm_mutator import (
    mutate_solver,
    repair_compile_error,
    repair_validation_error,
)
from evolve.model_router import route_with_retry
from evolve.observation import (
    compute_oracle_gap,
    format_family_summary,
    format_generation_report,
    format_oracle_gap,
    observe_generation,
)
from evolve.planner import decide
from evolve.prompt_sampler import load_case, _sample_cases
from evolve.reflector import analyze as reflect_analyze
from evolve.state import EvolutionState, SolverRecord


ROOT = Path(__file__).resolve().parents[1]
SEED_SOLVERS = [
    {"name": "seed_solvers.greedy_single", "family": "greedy_pair"},
    {"name": "seed_solvers.greedy_multi", "family": "greedy_multi"},
    {"name": "seed_solvers.local_search", "family": "local_search"},
    {"name": "seed_solvers.exact_small", "family": "oracle_exact"},
    {"name": "seed_solvers.order_scarcity_greedy", "family": "order_scarcity_greedy"},
]
SEED_FAMILY_MAP: dict[str, str] = {s["name"]: s["family"] for s in SEED_SOLVERS}


def _load_config(config_path: str | None) -> dict[str, Any]:
    """加载 YAML 配置文件。"""
    import yaml

    if config_path is None:
        # 默认使用 default.yaml
        config_path = str(ROOT / "configs" / "debug.yaml")

    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _update_population(state: EvolutionState, record: SolverRecord) -> None:
    """将求解器记录加入种群，并按规则修剪。

    保留规则:
    1. 全局 best_solver 始终保留
    2. 每个 family 保留该 family 的最优 solver
    3. 剩余名额保留最近加入的 solver（按 generation 降序）
    """
    max_size = state.config.get("evolution", {}).get("population_size", 5)

    # 去重：按 name 去重
    existing_names = {r.name for r in state.population}
    if record.name not in existing_names:
        state.population.append(record)

    if len(state.population) <= max_size:
        return

    # 收集必须保留的: global best + per-family best (from population)
    must_keep: set[str] = set()
    if state.best_solver:
        must_keep.add(state.best_solver.name)

    # 每个 family 保留 population 中的最佳
    family_best: dict[str, tuple[str, int, float]] = {}  # family → (name, accepted, score)
    for r in state.population:
        f = r.family or "unknown"
        if f not in family_best:
            family_best[f] = (r.name, r.total_accepted, r.total_score)
        else:
            prev_name, prev_acc, prev_score = family_best[f]
            if r.total_accepted != prev_acc:
                if r.total_accepted > prev_acc:
                    family_best[f] = (r.name, r.total_accepted, r.total_score)
            elif r.total_score < prev_score:
                family_best[f] = (r.name, r.total_accepted, r.total_score)
    for name, _, _ in family_best.values():
        must_keep.add(name)

    # 分类
    keep: list[SolverRecord] = []
    rest: list[SolverRecord] = []
    for r in state.population:
        if r.name in must_keep:
            keep.append(r)
        else:
            rest.append(r)

    # 补充最近的
    rest.sort(key=lambda r: -r.generation)
    while len(keep) < max_size and rest:
        keep.append(rest.pop(0))

    state.population = keep


def _evaluate_seed_solvers(state: EvolutionState) -> None:
    """对种子求解器做一轮评测，建立基线。"""
    cfg = state.config
    cases_dir = cfg.get("evaluation", {}).get("cases_dir", "eval_cases")
    subsets = cfg.get("evaluation", {}).get("subsets", ["small"])
    time_limit = cfg.get("solver", {}).get("time_limit_per_case", 5.0)
    max_output_bytes = cfg.get("sandbox", {}).get("max_output_bytes", 102400)

    print("=== 评测种子求解器 ===")

    for seed in SEED_SOLVERS:
        seed_name = seed["name"]
        seed_family = seed["family"]
        code = read_solver(seed_name)
        results = evaluate_solver_code_batch(
            solver_code=code,
            cases_dir=cases_dir,
            subsets=subsets,
            time_limit=time_limit,
            max_output_bytes=max_output_bytes,
        )
        agg = aggregate_results(results)

        record = SolverRecord(
            name=seed_name,
            code=code,
            generation=0,
            total_accepted=agg["total_accepted"],
            total_score=agg["total_score"],
            cases_passed=agg["cases_passed"],
            cases_failed=agg["cases_failed"],
            per_case=agg["per_case"],
            family=seed_family,
            mutation_type="seed",
        )
        state.history.append(record)
        record_solver(record)
        _update_population(state, record)

        status = "OK" if agg["cases_failed"] == 0 else f"FAIL({agg['cases_failed']})"
        print(f"  [{status}] {seed_name} (family={seed_family}): "
              f"accepted={agg['total_accepted']}, score={agg['total_score']:.1f}")

        # 更新最优
        if state.is_better_than_best(agg["total_accepted"], agg["total_score"]):
            state.best_solver = record

    if state.best_solver:
        print(f"\n最优种子: {state.best_solver.name} "
              f"(accepted={state.best_solver.total_accepted}, "
              f"score={state.best_solver.total_score:.1f})\n")
    state.seed_solvers = [s["name"] for s in SEED_SOLVERS]


# ---------------------------------------------------------------------------
# 主循环
# ---------------------------------------------------------------------------

def run(config_path: str | None = None) -> dict[str, Any]:
    """运行完整演化循环。

    Args:
        config_path: YAML 配置文件路径。为 None 时使用 configs/debug.yaml。

    Returns:
        最终结果摘要。
    """
    # 初始化
    config = _load_config(config_path)
    state = EvolutionState(config=config)
    state.started_at = time.monotonic()

    cfg_evolution = config.get("evolution", {})
    max_gens = cfg_evolution.get("max_generations", 10)
    time_budget = cfg_evolution.get("time_budget_minutes", 30)
    dry_run = cfg_evolution.get("dry_run", False)

    budget = Budget(
        total_seconds=time_budget * 60,
        per_case_seconds=config.get("solver", {}).get("time_limit_per_case", 5.0),
        max_generations=max_gens,
    )

    mode_label = "[DRY-RUN]" if dry_run else "[LIVE]"
    print(f"=== AutoSolver-Evolve {mode_label} ===\n"
          f"最大代数: {max_gens}, 时间预算: {time_budget} 分钟\n")

    # Phase 1: 种子求解器基线
    _evaluate_seed_solvers(state)

    if state.best_solver is None:
        print("错误: 无可用种子求解器。")
        return {"error": "无可用种子求解器"}

    # Phase 2: 演化主循环
    for gen in range(1, max_gens + 1):
        state.generation = gen
        write_log(gen, "INFO", f"开始第 {gen} 代")

        if budget.is_exhausted():
            print(f"\n预算耗尽，停止于第 {gen} 代。")
            state.should_stop = True
            state.stop_reason = f"时间/资源预算耗尽（耗时 {budget.elapsed():.0f}s）"
            break

        # 2a. 规划
        plan = decide(state)
        if plan.action == "stop":
            print(f"\n规划器决定停止: {plan.reason}")
            state.should_stop = True
            state.stop_reason = plan.reason
            break

        # 2b. 选择父求解器
        parent_name = plan.parent_solver_name or state.best_solver.name
        parent_code = read_solver(parent_name)
        parent_record = next(
            (r for r in state.history if r.name == parent_name),
            state.best_solver,
        )
        state.current_parent = parent_record

        print(f"\n--- 第 {gen} 代 ---")
        print(f"行动: {plan.action}, 父求解器: {parent_name}, 理由: {plan.reason}")

        # 2c. 调用 LLM 生成代码
        if dry_run:
            child_code = parent_code
            state.current_child_name = f"generated_solvers.solver_{gen:04d}"
            print(f"  [dry-run] 复用父求解器代码，跳过 LLM 调用")
            state.current_generation_error = ""
            state.current_generation_error_reason = ""
            # 复用父代码时构造一个通过的提取结果
            extract_result = extract_solver_code(child_code)
            # dry-run 时 mutation_type 保持 plan.action
        elif plan.action == "repair":
            # --- 修复模式 ---
            repair_task = _pick_repair_task(state)
            _print_llm_header(repair_task)
            t_llm = time.monotonic()
            client = route_with_retry(repair_task, config)
            if client is None:
                print("  [LLM] [FAIL] 无可用 LLM 客户端，跳过本轮。")
                continue

            example = _get_example_case(config)
            error_code = state.current_child_code or parent_code
            error_msg = state.current_compile_error or state.current_generation_error_reason or "未知错误"
            if repair_task == "repair_compile":
                raw_response, meta = repair_compile_error(
                    client=client,
                    solver_code=error_code,
                    error_message=error_msg,
                    example_case=example,
                )
            elif repair_task == "repair_validation":
                raw_response, meta = repair_validation_error(
                    client=client,
                    solver_code=error_code,
                    validation_errors=error_msg,
                    example_case=example,
                )
            else:
                raw_response, meta = mutate_solver(
                    client=client,
                    parent_code=error_code,
                    accepted_count=0,
                    total_score=float("inf"),
                    passed=0,
                    total_cases=1,
                    example_case=example,
                )

            llm_elapsed = time.monotonic() - t_llm
            budget.record_llm_call()
            state.total_llm_calls += 1
            # 使用新的提取器
            extract_result = extract_solver_code(
                raw_response, finish_reason=meta.get("finish_reason", "stop")
            )
            child_code = extract_result.code
            state.current_child_name = f"generated_solvers.solver_repair_{gen:04d}"
            _save_prompt_from_meta(gen, repair_task, meta)
            _print_llm_result(meta, llm_elapsed)
            _print_extraction_result(extract_result)
        else:
            # --- 正常变异（含 switch_parent） ---
            task_label = "mutate" if plan.action == "mutate" else f"mutate ({plan.action})"
            _print_llm_header(task_label)
            t_llm = time.monotonic()
            client = route_with_retry("mutate", config)
            if client is None:
                print("  [LLM] [FAIL] 无可用 LLM 客户端，跳过本轮。")
                continue

            example = _get_example_case(config)
            is_ollama = type(client).__name__ == "OllamaClient"
            raw_response, meta = mutate_solver(
                client=client,
                parent_code=parent_code,
                accepted_count=parent_record.total_accepted if parent_record else 0,
                total_score=parent_record.total_score if parent_record else 0,
                passed=parent_record.cases_passed if parent_record else 0,
                total_cases=(parent_record.cases_passed + parent_record.cases_failed) if parent_record else 0,
                example_case=example,
                compact=is_ollama,
            )
            llm_elapsed = time.monotonic() - t_llm
            budget.record_llm_call()
            state.total_llm_calls += 1
            # 使用新的提取器
            extract_result = extract_solver_code(
                raw_response, finish_reason=meta.get("finish_reason", "stop")
            )
            child_code = extract_result.code
            state.current_child_name = f"generated_solvers.solver_{gen:04d}"
            _save_prompt_from_meta(gen, task_label, meta)
            _print_llm_result(meta, llm_elapsed)
            _print_extraction_result(extract_result)

        state.current_child_code = child_code

        # 2d. 验证代码合法性（使用新的提取结果）
        if not extract_result.ok:
            state.current_compile_error = extract_result.reason
            state.current_generation_error = extract_result.error_type
            state.current_generation_error_reason = extract_result.reason
            state.total_compile_errors += 1
            budget.record_compile_error()
            write_log(gen, "ERROR", f"代码提取失败 [{extract_result.error_type}]: {extract_result.reason}")
            print(f"  代码错误 [{extract_result.error_type}]: {extract_result.reason}")
            if extract_result.truncated:
                print(f"  建议: 增大 max_tokens 或使用 compact prompt 避免截断")
            continue

        # 2e. 保存生成的求解器（只有通过提取+编译检查的才保存）
        solver_path = save_solver(child_code)
        state.current_child_name = f"generated_solvers.{solver_path.stem}"
        write_log(gen, "INFO", f"求解器已保存: {state.current_child_name}")

        # 2f. 评测
        cases_dir = config.get("evaluation", {}).get("cases_dir", "eval_cases")
        subsets = config.get("evaluation", {}).get("subsets", ["small", "medium"])
        case_time_limit = budget.case_time_limit()
        max_output_bytes = config.get("sandbox", {}).get("max_output_bytes", 102400)

        print(f"  评测中... ({len(subsets)} 个子集, {case_time_limit:.0f}s/用例)")
        results = evaluate_solver_code_batch(
            solver_code=child_code,
            cases_dir=cases_dir,
            subsets=subsets,
            time_limit=case_time_limit,
            max_output_bytes=max_output_bytes,
        )
        agg = aggregate_results(results)

        # 2g. 记录
        parent_family = parent_record.family if parent_record and parent_record.family else "generated"
        child_record = SolverRecord(
            name=state.current_child_name,
            code=child_code,
            parent=parent_name,
            generation=gen,
            total_accepted=agg["total_accepted"],
            total_score=agg["total_score"],
            cases_passed=agg["cases_passed"],
            cases_failed=agg["cases_failed"],
            per_case=agg["per_case"],
            family=parent_family,
            mutation_type=("switch_parent_mutate" if plan.action == "switch_parent"
                           else plan.action),
        )

        if agg["cases_failed"] > 0:
            state.total_validation_failures += 1

        state.history.append(child_record)
        record_solver(child_record)

        # 2h. 基线保护
        guard_result = guard_check(
            candidate=child_record,
            baseline=state.best_solver,
            config=config.get("baseline_guard"),
        )
        write_log(gen, "INFO", f"基线检查: {'通过' if guard_result.accepted else '拒绝'} - {guard_result.reason}")

        if not guard_result.accepted:
            print(f"  基线保护拒绝: {guard_result.reason}")
            continue

        # 基线保护通过 → 加入种群
        _update_population(state, child_record)

        # 2i. 观察与改进判定
        obs = observe_generation(state, agg["per_case"])
        print(format_generation_report(obs))
        print(format_family_summary(state))

        if config.get("evaluation", {}).get("oracle_gap", False):
            gap = compute_oracle_gap(state, agg["per_case"])
            print(format_oracle_gap(gap))

        if obs["is_improvement"]:
            old_acc = state.best_solver.total_accepted if state.best_solver else 0
            old_score = state.best_solver.total_score if state.best_solver else 0
            state.mark_improvement(
                parent_name=parent_name,
                child_name=child_record.name,
                old_accepted=old_acc,
                new_accepted=child_record.total_accepted,
                old_score=old_score,
                new_score=child_record.total_score,
            )
            state.best_solver = child_record
            append_strategy_note(
                f"第 {gen} 代改进: {child_record.name}\n"
                f"  订单数: {old_acc} → {child_record.total_accepted}\n"
                f"  分数: {old_score:.1f} → {child_record.total_score:.1f}"
            )

        # 2j. 保存状态
        save_state(state)

    # Phase 3: 反思与总结
    print("\n=== 演化完成 ===")
    reflection = reflect_analyze(state)
    print(reflection)
    append_strategy_note(f"最终反思:\n{reflection}")

    final = state.summary()
    print(f"\n最终状态:")
    print(f"  代数: {final['generation']}")
    print(f"  耗时: {final['elapsed_seconds']}s")
    print(f"  LLM 调用: {final['total_llm_calls']}")
    print(f"  改进次数: {final['improvements']}")
    if final["best_solver"]:
        print(f"  最优求解器: {final['best_solver']['name']}")
        print(f"  最优结果: accepted={final['best_solver']['accepted']}, "
              f"score={final['best_solver']['score']}")

    return final


def _get_example_case(config: dict[str, Any]) -> str:
    """获取一个示例用例的 JSON 字符串（始终用 small 用例，避免大文件撑爆 prompt）。"""
    cases_dir = config.get("evaluation", {}).get("cases_dir", "eval_cases")
    case_files = _sample_cases(cases_dir, ["small"], max_cases=1)
    if not case_files:
        case_files = _sample_cases(cases_dir, ["medium"], max_cases=1)
    if case_files:
        case_text = load_case(case_files[0])
        if len(case_text) > 4096:
            return '{"note": "large case omitted for brevity", "orders": [{"id": "o1"}], "riders": [{"id": "r1"}]}'
        return case_text
    return "{}"


def _pick_repair_task(state: EvolutionState) -> str:
    """根据当前错误类型选择合适的修复任务。"""
    error = state.current_generation_error or ""
    if error in (ErrorType.COMPILE_ERROR, ErrorType.TRUNCATED):
        return "repair_compile"
    if error == ErrorType.NO_SOLVE:
        return "repair_compile"  # 缺少 solve 可能是截断/格式问题
    # 默认用编译修复
    return "repair_compile"


def _save_prompt_from_meta(gen: int, task: str, meta: dict) -> None:
    """从 LLM 返回的 meta 中提取并保存真实的 system/user prompt。"""
    sys_prompt = meta.get("system_prompt", "")
    user_prompt = meta.get("user_prompt", "")
    if sys_prompt or user_prompt:
        save_prompt(gen, task, sys_prompt, user_prompt)


def _print_extraction_result(result) -> None:
    """打印代码提取结果摘要。"""
    if result.ok:
        if result.truncated:
            print(f"  [提取] OK (可能截断): {result.reason}")
        else:
            print(f"  [提取] OK: {result.reason}")
    else:
        print(f"  [提取] FAIL [{result.error_type}]: {result.reason}")


def _print_llm_header(task: str) -> None:
    """打印 LLM 调用头部信息。"""
    print(f"  [LLM] ========== 调用 LLM ({task}) ==========")


def _print_llm_result(meta: dict, elapsed: float) -> None:
    """打印 LLM 调用结果摘要。"""
    usage = meta.get("usage", {})
    model = meta.get("model", "?")
    finish = meta.get("finish_reason", "?")
    prompt_tok = usage.get("prompt", 0)
    comp_tok = usage.get("completion", 0)
    total_tok = usage.get("total", prompt_tok + comp_tok)
    print(f"  [LLM] 完成: model={model}, tokens={total_tok} "
          f"(in={prompt_tok}, out={comp_tok}), "
          f"finish={finish}, 耗时={elapsed:.1f}s")
    write_log(0, "LLM", f"model={model} tokens={total_tok} elapsed={elapsed:.1f}s "
             f"finish={finish}")
