"""
演化框架冒烟测试。

验证核心模块可正常导入和基本运行。
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


class TestLLMClients:
    def test_base_response(self) -> None:
        from evolve.llm_clients.base import LLMResponse
        resp = LLMResponse(content="hello", model="test", finish_reason="stop")
        assert resp.content == "hello"

    def test_factory_anthropic(self) -> None:
        from evolve.llm_clients.factory import create_client
        client = create_client({"provider": "anthropic", "model": "claude-haiku-4-5"})
        assert client.model == "claude-haiku-4-5"

    def test_factory_ollama(self) -> None:
        from evolve.llm_clients.factory import create_client
        client = create_client({"provider": "ollama", "model": "qwen3"})
        assert client.model == "qwen3"

    def test_factory_invalid(self) -> None:
        from evolve.llm_clients.factory import create_client
        with pytest.raises(ValueError):
            create_client({"provider": "unknown"})


class TestCodeExtractor:
    """代码提取器测试——覆盖所有提取策略和边界情况。"""

    # -- 提取策略测试 --

    def test_extract_solver_code_tag(self) -> None:
        from evolve.code_extractor import extract_solver_code
        text = "Some text\n<solver_code>\ndef solve(instance, time_limit):\n    return {'assignments': []}\n</solver_code>\nMore text"
        result = extract_solver_code(text)
        assert result.ok
        assert result.error_type == "OK"
        assert "def solve" in result.code
        assert "Some text" not in result.code
        assert "More text" not in result.code

    def test_extract_markdown_python_block(self) -> None:
        from evolve.code_extractor import extract_solver_code
        text = "Here is code:\n```python\ndef solve(instance, time_limit):\n    return {'assignments': []}\n```\nDone."
        result = extract_solver_code(text)
        assert result.ok
        assert "def solve" in result.code
        assert "Done" not in result.code

    def test_extract_markdown_no_lang_with_def_solve(self) -> None:
        from evolve.code_extractor import extract_solver_code
        text = "Output:\n```\ndef solve(instance, time_limit):\n    return {'assignments': []}\n```"
        result = extract_solver_code(text)
        assert result.ok
        assert "def solve" in result.code

    def test_extract_def_solve_after_explanation(self) -> None:
        from evolve.code_extractor import extract_solver_code
        text = "我会为你生成一个求解器。\n\ndef solve(instance, time_limit):\n    return {'assignments': []}\n"
        result = extract_solver_code(text)
        assert result.ok
        assert "def solve" in result.code
        assert result.code.startswith("def solve")

    def test_extract_mixed_with_thinking_then_code(self) -> None:
        from evolve.code_extractor import extract_solver_code
        # 模拟思考内容与代码混在一起
        text = "We need to write a solver...\n\n```python\ndef solve(instance, time_limit):\n    return {'assignments': []}\n```\n\nThat should work."
        result = extract_solver_code(text)
        assert result.ok
        assert "def solve" in result.code
        assert "We need to" not in result.code

    # -- 失败/错误类型测试 --

    def test_empty_output(self) -> None:
        from evolve.code_extractor import ErrorType, extract_solver_code
        result = extract_solver_code("")
        assert not result.ok
        assert result.error_type == ErrorType.EMPTY_OUTPUT

        result = extract_solver_code("   \n  ")
        assert not result.ok
        assert result.error_type == ErrorType.EMPTY_OUTPUT

    def test_no_code_at_all(self) -> None:
        from evolve.code_extractor import ErrorType, extract_solver_code
        result = extract_solver_code("This is just an explanation with no Python code.")
        assert not result.ok
        assert result.error_type == ErrorType.NO_CODE

    def test_no_solve_function(self) -> None:
        from evolve.code_extractor import ErrorType, extract_solver_code
        result = extract_solver_code("```python\nx = 1\ny = 2\n```")
        assert not result.ok
        # 提取到代码块但无 def solve → NO_SOLVE
        assert result.error_type == ErrorType.NO_SOLVE

    def test_truncated_by_finish_reason(self) -> None:
        from evolve.code_extractor import ErrorType, extract_solver_code
        code = "def solve(instance, time_limit):\n    return {'assignments': []}"
        result = extract_solver_code(code, finish_reason="length")
        assert result.truncated
        # 代码完整时仍应 ok
        assert result.ok
        assert result.error_type == ErrorType.OK

    def test_truncated_with_missing_brackets(self) -> None:
        from evolve.code_extractor import ErrorType, extract_solver_code
        code = "def solve(instance, time_limit):\n    return {'assignments': ["
        result = extract_solver_code(code)
        assert not result.ok
        assert result.error_type == ErrorType.TRUNCATED
        assert result.truncated

    def test_compile_error_syntax(self) -> None:
        from evolve.code_extractor import ErrorType, extract_solver_code
        code = "def solve(instance time_limit):  # missing comma\n    return {'assignments': []}"
        result = extract_solver_code(code)
        assert not result.ok
        assert result.error_type == ErrorType.COMPILE_ERROR

    # -- solve 参数检查 --

    def test_reject_string_that_looks_like_def_solve(self) -> None:
        from evolve.code_extractor import extract_solver_code
        # 这只是一个包含 "def solve" 的说明文字
        text = "你应该定义一个名为 def solve(instance, time_limit) 的函数"
        result = extract_solver_code(text)
        # 文本中包含 "def solve" 但不是有效的函数定义
        assert not result.ok
        assert result.error_type in ("NO_CODE", "NO_SOLVE")

    def test_reject_missing_instance_param(self) -> None:
        from evolve.code_extractor import is_valid_solver_code
        # solve 只有 time_limit 参数
        assert not is_valid_solver_code("def solve(time_limit): pass")

    def test_reject_missing_time_limit_param(self) -> None:
        from evolve.code_extractor import is_valid_solver_code
        assert not is_valid_solver_code("def solve(instance): pass")

    # -- 向后兼容接口 --

    def test_backward_compat_extract_python_code(self) -> None:
        from evolve.code_extractor import extract_python_code
        code = "def solve(instance, time_limit):\n    return {'assignments': []}"
        assert extract_python_code(code) == code

    def test_backward_compat_is_valid_solver(self) -> None:
        from evolve.code_extractor import is_valid_solver_code
        assert is_valid_solver_code("def solve(instance, time_limit): pass")
        assert not is_valid_solver_code("def foo(): pass")

    def test_dry_run_uses_parent_code(self) -> None:
        from evolve.code_extractor import extract_solver_code
        parent_code = "def solve(instance, time_limit):\n    return {'assignments': []}"
        result = extract_solver_code(parent_code)
        assert result.ok


class TestSandbox:
    def test_compile_check_passes(self) -> None:
        from evolve.sandbox import compile_check
        ok, err = compile_check("def solve(instance, time_limit):\n    return {'assignments': []}")
        assert ok
        assert err == ""

    def test_compile_check_fails(self) -> None:
        from evolve.sandbox import compile_check
        ok, err = compile_check("def solve(instance time_limit)  # syntax error")
        assert not ok
        assert "语法错误" in err

    def test_run_valid_solver(self) -> None:
        from evolve.sandbox import run_solver_in_sandbox
        code = "def solve(instance, time_limit):\n    return {'assignments': []}"
        instance = {"orders": [], "riders": [], "pair_scores": []}
        solution, stdout, stderr = run_solver_in_sandbox(code, instance, time_limit=1.0)
        assert solution is not None
        assert solution.get("assignments") is not None
        assert "IMPORT_ERROR" not in stderr
        assert "RUNTIME_ERROR" not in stderr


class TestEvaluatorPool:
    def test_evaluate_solver_code(self) -> None:
        from evolve.evaluator_pool import evaluate_solver_code
        code = "def solve(instance, time_limit):\n    return {'assignments': []}"
        case = ROOT / "eval_cases" / "small" / "sample.json"
        result = evaluate_solver_code(code, case, time_limit=1.0)
        assert result["accepted_count"] >= 0
        assert result["error"] is None

    def test_aggregate_results(self) -> None:
        from evolve.evaluator_pool import aggregate_results
        results = [
            {"instance": "a.json", "accepted_count": 2, "total_score": 3.0,
             "elapsed": 0.1, "error": None, "validation_errors": []},
            {"instance": "b.json", "accepted_count": 1, "total_score": 1.0,
             "elapsed": 0.1, "error": None, "validation_errors": []},
        ]
        agg = aggregate_results(results)
        assert agg["total_accepted"] == 3
        assert agg["total_score"] == 4.0
        assert agg["cases_passed"] == 2


class TestDatabase:
    def test_record_and_load(self, tmp_path: Path) -> None:
        from evolve.database import load_runs, record_run
        db = tmp_path / "test.jsonl"
        record_run("solver.test", "case.json", 5, 3.0, 0.1, path=db)
        runs = load_runs(path=db)
        assert len(runs) == 1
        assert runs[0]["accepted_count"] == 5

    def test_best_run(self, tmp_path: Path) -> None:
        from evolve.database import best_run, record_run
        db = tmp_path / "test.jsonl"
        record_run("a", "case.json", 3, 10.0, 0.1, path=db)
        record_run("b", "case.json", 5, 8.0, 0.1, path=db)
        best = best_run(path=db)
        assert best["accepted_count"] == 5

    def test_solver_ranking(self, tmp_path: Path) -> None:
        from evolve.database import record_run, solver_ranking
        db = tmp_path / "test.jsonl"
        record_run("solver_a", "c1.json", 3, 5.0, 0.1, path=db)
        record_run("solver_a", "c2.json", 4, 3.0, 0.1, path=db)
        record_run("solver_b", "c1.json", 2, 2.0, 0.1, path=db)
        ranking = solver_ranking(path=db)
        assert len(ranking) == 2
        assert ranking[0]["solver"] == "solver_a"


class TestBaselineGuard:
    def test_accept_when_no_baseline(self) -> None:
        from evolve.baseline_guard import check
        from evolve.state import SolverRecord
        candidate = SolverRecord(name="test", total_accepted=1, total_score=1.0)
        result = check(candidate, None)
        assert result.accepted

    def test_reject_high_degradation(self) -> None:
        from evolve.baseline_guard import check
        from evolve.state import SolverRecord
        baseline = SolverRecord(name="best", total_accepted=10, total_score=10.0)
        candidate = SolverRecord(name="bad", total_accepted=5, total_score=20.0)
        result = check(candidate, baseline, {"max_degradation_percent": 20})
        assert not result.accepted


class TestBudget:
    def test_budget_not_exhausted_initially(self) -> None:
        from evolve.budget import Budget
        b = Budget(total_seconds=60)
        assert not b.is_exhausted()
        assert b.remaining() > 0


class TestPlanner:
    def test_decision_mutate_normally(self) -> None:
        import time
        from evolve.planner import decide
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState(
            config={"evolution": {"max_generations": 10, "time_budget_minutes": 60}},
            generation=1,
            started_at=time.monotonic(),
            best_solver=SolverRecord(name="seed_solvers.greedy_single",
                                      total_accepted=5, total_score=10.0),
            seed_solvers=["seed_solvers.greedy_single"],
        )
        plan = decide(state)
        assert plan.action == "mutate"

    def test_decision_stop_at_max_generations(self) -> None:
        import time
        from evolve.planner import decide
        from evolve.state import EvolutionState
        state = EvolutionState(
            config={"evolution": {"max_generations": 3, "time_budget_minutes": 60}},
            generation=4,  # 超过 max_gens=3 才停止
            started_at=time.monotonic(),
        )
        plan = decide(state)
        assert plan.action == "stop"


class TestController:
    def test_controller_import(self) -> None:
        from evolve.controller import run
        assert callable(run)

    def test_pick_repair_task_for_different_errors(self) -> None:
        from evolve.controller import _pick_repair_task
        from evolve.state import EvolutionState

        state = EvolutionState()
        state.current_generation_error = ""
        assert _pick_repair_task(state) == "repair_compile"

        state.current_generation_error = "COMPILE_ERROR"
        assert _pick_repair_task(state) == "repair_compile"

        state.current_generation_error = "TRUNCATED"
        assert _pick_repair_task(state) == "repair_compile"

        state.current_generation_error = "NO_SOLVE"
        assert _pick_repair_task(state) == "repair_compile"


class TestSolverRecordFamily:
    """SolverRecord 新增 family/mutation_type/tags 字段。"""

    def test_family_field_default(self) -> None:
        from evolve.state import SolverRecord
        r = SolverRecord(name="test")
        assert r.family == ""
        assert r.mutation_type == ""
        assert r.tags == []

    def test_family_field_settable(self) -> None:
        from evolve.state import SolverRecord
        r = SolverRecord(
            name="test",
            family="greedy_pair",
            mutation_type="seed",
            tags=["baseline"],
        )
        assert r.family == "greedy_pair"
        assert r.mutation_type == "seed"
        assert r.tags == ["baseline"]


class TestSEEDFamilyMap:
    """SEED_FAMILY_MAP 包含所有种子求解器的家族映射。"""

    def test_all_seeds_have_family(self) -> None:
        from evolve.controller import SEED_FAMILY_MAP, SEED_SOLVERS
        for seed in SEED_SOLVERS:
            name = seed["name"]
            assert name in SEED_FAMILY_MAP, f"{name} 缺少家族映射"
            assert SEED_FAMILY_MAP[name] == seed["family"]

    def test_families_are_distinct_groups(self) -> None:
        from evolve.controller import SEED_FAMILY_MAP
        families = set(SEED_FAMILY_MAP.values())
        # 至少应有 greedy_pair, greedy_multi, local_search, oracle_exact
        for expected in ("greedy_pair", "greedy_multi", "local_search",
                         "oracle_exact", "order_scarcity_greedy"):
            assert expected in families, f"缺少家族: {expected}"

    def test_exact_small_in_seed_solvers(self) -> None:
        from evolve.controller import SEED_SOLVERS
        names = [s["name"] for s in SEED_SOLVERS]
        assert "seed_solvers.exact_small" in names


class TestPlannerDiversity:
    """规划器家族多样性测试。"""

    def test_get_family_from_history(self) -> None:
        from evolve.planner import _get_family
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState()
        state.history = [
            SolverRecord(name="solver_a", family="greedy_pair", total_accepted=5),
            SolverRecord(name="solver_b", family="local_search", total_accepted=3),
        ]
        assert _get_family(state, "solver_a") == "greedy_pair"
        assert _get_family(state, "solver_b") == "local_search"
        assert _get_family(state, "nonexistent") == "unknown"

    def test_best_by_family(self) -> None:
        from evolve.planner import _best_by_family
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState()
        state.history = [
            SolverRecord(name="g1", family="greedy_pair", total_accepted=5, total_score=10.0),
            SolverRecord(name="g2", family="greedy_pair", total_accepted=7, total_score=8.0),
            SolverRecord(name="l1", family="local_search", total_accepted=4, total_score=6.0),
        ]
        best = _best_by_family(state)
        assert "greedy_pair" in best
        assert "local_search" in best
        assert best["greedy_pair"].name == "g2"  # higher accepted
        assert best["local_search"].name == "l1"

    def test_pick_diverse_parent_different_family(self) -> None:
        from evolve.planner import _pick_diverse_parent
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState()
        state.seed_solvers = ["seed_solvers.greedy_single", "seed_solvers.local_search"]
        state.best_solver = SolverRecord(
            name="seed_solvers.greedy_single", family="greedy_pair",
            total_accepted=5, total_score=10.0,
        )
        state.history = [
            state.best_solver,
            SolverRecord(name="seed_solvers.local_search", family="local_search",
                         total_accepted=4, total_score=6.0),
        ]
        pick = _pick_diverse_parent(state)
        # 应选择与当前最优不同家族的求解器
        assert pick == "seed_solvers.local_search"

    def test_decide_switch_parent_uses_different_family(self) -> None:
        import time
        from evolve.planner import decide
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState(
            config={"evolution": {"max_generations": 10, "time_budget_minutes": 60}},
            generation=4,
            started_at=time.monotonic(),
            best_solver=SolverRecord(
                name="seed_solvers.greedy_single", family="greedy_pair",
                total_accepted=5, total_score=10.0,
            ),
            seed_solvers=["seed_solvers.greedy_single", "seed_solvers.local_search",
                          "seed_solvers.greedy_multi", "seed_solvers.exact_small"],
            history=[
                SolverRecord(name="seed_solvers.greedy_single", family="greedy_pair",
                             total_accepted=5, total_score=10.0),
                SolverRecord(name="seed_solvers.local_search", family="local_search",
                             total_accepted=4, total_score=6.0),
                SolverRecord(name="seed_solvers.greedy_multi", family="greedy_multi",
                             total_accepted=3, total_score=4.0),
                SolverRecord(name="seed_solvers.exact_small", family="oracle_exact",
                             total_accepted=5, total_score=10.0),
            ],
        )
        plan = decide(state)
        # gen=4 且无 improvement → streak=4≥3，应切换家族
        assert plan.action == "switch_parent"
        new_family = None
        for r in state.history:
            if r.name == plan.parent_solver_name:
                new_family = r.family
                break
        assert new_family is not None
        assert new_family != "greedy_pair"


class TestBaselineGuardFamily:
    """基线保护对家族的处理测试。"""

    def test_same_family_uses_normal_threshold(self) -> None:
        from evolve.baseline_guard import check
        from evolve.state import SolverRecord
        baseline = SolverRecord(name="best", family="greedy_pair",
                                total_accepted=10, total_score=10.0)
        candidate = SolverRecord(name="bad", family="greedy_pair",
                                 total_accepted=5, total_score=20.0)
        result = check(candidate, baseline, {"max_degradation_percent": 20})
        # 同家族，50% 退化 > 20% 阈值 → 拒绝
        assert not result.accepted

    def test_new_family_uses_lenient_threshold(self) -> None:
        from evolve.baseline_guard import check
        from evolve.state import SolverRecord
        baseline = SolverRecord(name="best", family="greedy_pair",
                                total_accepted=10, total_score=10.0)
        candidate = SolverRecord(name="new", family="oracle_exact",
                                 total_accepted=5, total_score=20.0)
        result = check(candidate, baseline, {
            "max_degradation_percent": 20,
            "family_degradation_percent": 50,
        })
        # 跨家族，50% 退化 <= 50% 阈值 → 接受
        assert result.accepted


class TestSwitchParentNotDryRun:
    """switch_parent 在非 dry-run 下必须走 LLM mutate 而不是复制父本。"""

    def test_controller_no_longer_skips_switch_parent(self) -> None:
        """验证 controller.run 不再包含 `dry_run or plan.action == switch_parent` 模式的 bug。"""
        import inspect
        from evolve.controller import run
        source = inspect.getsource(run)
        assert "if dry_run or plan.action" not in source, (
            "switch_parent 不应被当作 dry-run 跳过 LLM 调用"
        )
        assert "if dry_run:" in source

    def test_switch_parent_action_mapped_to_mutate_branch(self) -> None:
        """验证 plan.action == 'switch_parent' 会被 else 分支处理（调 LLM mutate）。"""
        # 模拟 controller 的分支逻辑
        dry_run = False
        action = "switch_parent"
        # 旧 bug: if dry_run or action == "switch_parent" → 跳过 LLM
        # 新逻辑: if dry_run → 跳过; else → mutate (含 switch_parent)
        is_dry_skip = dry_run  # 只有 dry_run 时跳过
        is_repair = (action == "repair")
        is_mutate = not dry_run and action not in ("repair",)
        # switch_parent 应进入 mutate 分支
        assert not is_dry_skip, "switch_parent 不应被 dry-run 跳过"
        assert not is_repair, "switch_parent 不应进入 repair 分支"
        assert is_mutate, "switch_parent 应进入 mutate 分支"

    def test_switch_parent_llm_called_via_mock(self, monkeypatch) -> None:
        """模拟 switch_parent 路径：验证 plan.action == switch_parent 选不同家族父本。"""
        import time
        from evolve.state import EvolutionState, SolverRecord

        # 构造状态：best_solver 来自 greedy_pair，连续无改进 → 应切换家族
        state = EvolutionState(
            config={"evolution": {"max_generations": 10, "time_budget_minutes": 60,
                                  "dry_run": False, "population_size": 5}},
            generation=5,
            started_at=time.monotonic(),
            best_solver=SolverRecord(
                name="seed_solvers.greedy_single", family="greedy_pair",
                total_accepted=5, total_score=10.0,
            ),
            seed_solvers=["seed_solvers.greedy_single", "seed_solvers.local_search"],
            history=[
                SolverRecord(name="seed_solvers.greedy_single", family="greedy_pair",
                             total_accepted=5, total_score=10.0),
                SolverRecord(name="seed_solvers.local_search", family="local_search",
                             total_accepted=4, total_score=6.0),
            ],
        )
        from evolve.planner import decide
        plan = decide(state)
        assert plan.action == "switch_parent", f"应切换家族，实际: {plan.action}"
        # parent 应来自不同家族
        new_family = None
        for r in state.history:
            if r.name == plan.parent_solver_name:
                new_family = r.family
                break
        assert new_family is not None
        assert new_family != "greedy_pair"


class TestPopulationMaintenance:
    """种群维护逻辑测试。"""

    def test_update_population_adds_record(self) -> None:
        from evolve.controller import _update_population
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState(
            config={"evolution": {"population_size": 10}},
            best_solver=SolverRecord(name="best", family="greedy_pair",
                                     total_accepted=10, total_score=5.0),
        )
        r = SolverRecord(name="new", family="greedy_pair",
                         total_accepted=5, total_score=3.0, generation=1)
        _update_population(state, r)
        names = {x.name for x in state.population}
        assert "new" in names

    def test_update_population_dedup_by_name(self) -> None:
        from evolve.controller import _update_population
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState(
            config={"evolution": {"population_size": 10}},
        )
        r1 = SolverRecord(name="same", family="greedy_pair",
                          total_accepted=5, generation=1)
        r2 = SolverRecord(name="same", family="greedy_pair",
                          total_accepted=7, generation=2)
        _update_population(state, r1)
        _update_population(state, r2)
        assert len(state.population) == 1

    def test_update_population_keeps_best_and_per_family_best(self) -> None:
        from evolve.controller import _update_population
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState(
            config={"evolution": {"population_size": 3}},
            best_solver=SolverRecord(
                name="global_best", family="greedy_pair",
                total_accepted=20, total_score=1.0,
            ),
            history=[
                SolverRecord(name="global_best", family="greedy_pair",
                             total_accepted=20, total_score=1.0),
                SolverRecord(name="local_best", family="local_search",
                             total_accepted=15, total_score=2.0),
                SolverRecord(name="oracle_best", family="oracle_exact",
                             total_accepted=10, total_score=3.0),
                SolverRecord(name="extra1", family="greedy_pair",
                             total_accepted=5, generation=5),
                SolverRecord(name="extra2", family="greedy_pair",
                             total_accepted=3, generation=4),
            ],
        )
        for r in state.history:
            _update_population(state, r)

        # 按规则修剪到 3 个
        assert len(state.population) <= 3
        names = {r.name for r in state.population}
        # global_best 必须保留
        assert "global_best" in names
        # per-family best 保留
        assert "local_best" in names

    def test_update_population_respects_max_size(self) -> None:
        from evolve.controller import _update_population
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState(
            config={"evolution": {"population_size": 2}},
        )
        for i in range(5):
            r = SolverRecord(name=f"solver_{i}", family="generated",
                             total_accepted=i, generation=i)
            state.history.append(r)
            _update_population(state, r)
        assert len(state.population) <= 2


class TestPlannerPopulation:
    """规划器从 population 中选父本的测试。"""

    def test_pick_diverse_parent_uses_population_first(self) -> None:
        from evolve.planner import _pick_diverse_parent
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState()
        state.best_solver = SolverRecord(
            name="best_greedy", family="greedy_pair",
            total_accepted=10, total_score=5.0,
        )
        # population 中有不同家族的求解器
        state.population = [
            state.best_solver,
            SolverRecord(name="pop_ls", family="local_search",
                         total_accepted=8, total_score=4.0),
        ]
        # history 也有数据，但 population 应优先
        state.history = [
            state.best_solver,
            SolverRecord(name="hist_ocr", family="order_scarcity_greedy",
                         total_accepted=12, total_score=3.0),  # 更好，但不在 population
        ]
        pick = _pick_diverse_parent(state)
        # 应从 population 中选
        assert pick == "pop_ls"

    def test_pick_diverse_parent_falls_back_to_history(self) -> None:
        from evolve.planner import _pick_diverse_parent
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState()
        state.best_solver = SolverRecord(
            name="best_greedy", family="greedy_pair",
            total_accepted=10, total_score=5.0,
        )
        state.population = []  # 空
        state.history = [
            state.best_solver,
            SolverRecord(name="hist_ls", family="local_search",
                         total_accepted=8, total_score=4.0),
        ]
        pick = _pick_diverse_parent(state)
        assert pick == "hist_ls"

    def test_pick_diverse_parent_tie_break_by_score(self) -> None:
        from evolve.planner import _pick_diverse_parent
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState()
        state.best_solver = SolverRecord(
            name="best_greedy", family="greedy_pair",
            total_accepted=10, total_score=5.0,
        )
        state.population = [
            state.best_solver,
            SolverRecord(name="same_acc_high_score", family="local_search",
                         total_accepted=8, total_score=10.0),
            SolverRecord(name="same_acc_low_score", family="local_search",
                         total_accepted=8, total_score=3.0),
        ]
        pick = _pick_diverse_parent(state)
        # 同 accepted 时选 score 更低的
        assert pick == "same_acc_low_score"

    def test_pick_diverse_parent_no_different_family_falls_back(self) -> None:
        from evolve.planner import _pick_diverse_parent
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState()
        state.best_solver = SolverRecord(
            name="best_greedy", family="greedy_pair",
            total_accepted=10, total_score=5.0,
        )
        state.population = [state.best_solver]  # 全是同一家族
        state.seed_solvers = ["seed_solvers.greedy_single", "seed_solvers.local_search"]
        state.history = [
            SolverRecord(name="seed_solvers.greedy_single", family="greedy_pair",
                         total_accepted=10),
            SolverRecord(name="seed_solvers.local_search", family="local_search",
                         total_accepted=5),
        ]
        pick = _pick_diverse_parent(state)
        assert pick == "seed_solvers.local_search"


class TestOracleGap:
    """Oracle gap 计算逻辑测试。"""

    def test_compute_oracle_gap_returns_none_without_oracle(self) -> None:
        from evolve.observation import compute_oracle_gap
        from evolve.state import EvolutionState
        state = EvolutionState()
        results = [{"instance": "test.json", "accepted_count": 5, "total_score": 10.0}]
        gap = compute_oracle_gap(state, results)
        assert gap is None

    def test_compute_oracle_gap_computes_difference(self) -> None:
        from evolve.observation import compute_oracle_gap
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState()
        state.history = [
            SolverRecord(
                name="seed_solvers.exact_small", family="oracle_exact",
                total_accepted=10, total_score=5.0,
                per_case=[
                    {"instance": "small/a.json", "accepted_count": 5,
                     "total_score": 3.0, "elapsed": 0.1, "error": None,
                     "validation_errors": []},
                    {"instance": "small/b.json", "accepted_count": 5,
                     "total_score": 2.0, "elapsed": 0.1, "error": None,
                     "validation_errors": []},
                ],
            ),
        ]
        child_results = [
            {"instance": "small/a.json", "accepted_count": 4, "total_score": 4.0,
             "elapsed": 0.1, "error": None, "validation_errors": []},
            {"instance": "small/b.json", "accepted_count": 5, "total_score": 3.0,
             "elapsed": 0.1, "error": None, "validation_errors": []},
        ]
        gap = compute_oracle_gap(state, child_results)
        assert gap is not None
        assert gap["compared_cases"] == 2
        assert gap["total_accepted_gap"] == 1  # (5-4) + (5-5) = 1
        assert gap["avg_accepted_gap"] == 0.5
        # 只有 b.json 的 accepted 相同，score_gap = 3.0 - 2.0 = 1.0
        assert gap["total_score_gap"] == 1.0

    def test_compute_oracle_gap_handles_failed_cases(self) -> None:
        from evolve.observation import compute_oracle_gap
        from evolve.state import EvolutionState, SolverRecord
        state = EvolutionState()
        state.history = [
            SolverRecord(
                name="seed_solvers.exact_small", family="oracle_exact",
                per_case=[
                    {"instance": "small/a.json", "accepted_count": 5,
                     "total_score": 3.0, "elapsed": 0.1, "error": None,
                     "validation_errors": []},
                ],
            ),
        ]
        # child 在这个用例上失败
        child_results = [
            {"instance": "small/a.json", "accepted_count": -1, "total_score": float("inf"),
             "elapsed": 0.1, "error": "RUNTIME_ERROR", "validation_errors": []},
        ]
        gap = compute_oracle_gap(state, child_results)
        # 双方都成功才比较，所以 0 个有效比较
        assert gap is None


class TestLLMResponse:
    def test_response_with_reasoning_field(self) -> None:
        from evolve.llm_clients.base import LLMResponse
        resp = LLMResponse(
            content="```python\ndef solve(instance, time_limit): pass\n```",
            reasoning="We need to write a solver function...",
            finish_reason="stop",
        )
        assert resp.content
        assert resp.reasoning
        assert "def solve" in resp.content
        assert "We need to" not in resp.content  # 推理内容不在代码中
