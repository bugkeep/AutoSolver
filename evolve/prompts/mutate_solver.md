你是一位组合优化算法专家。你需要改进一个求解"配送订单-骑手分配问题"的 Python 求解器。

## 问题描述

给定一组订单（orders）、一组骑手（riders）以及每个 (订单, 骑手) 配对的分数（score），求解器需要输出一个分配方案（assignments），满足：

1. 每个订单分配的骑手数量不超过 `max_riders_per_order`
2. 每个骑手分配的订单数量不超过 `max_orders_per_rider`
3. 每个分配必须在 `pair_scores` 中存在
4. 不允许重复分配

## 优化目标（按优先级）

1. 最大化被分配的订单数量（accepted_count）
2. 在订单数量相同时，最小化总分（total_score）

## 当前求解器代码

```python
{{parent_code}}
```

## 评测反馈

当前求解器在评测集上的表现：
- 总分配订单数: {{accepted_count}}
- 总分数: {{total_score}}
- 通过用例数: {{passed}} / {{total_cases}}

{{#failed_cases}}
失败的用例：
{{failed_cases}}
{{/failed_cases}}

## 示例输入

```json
{{example_case}}
```

## 要求

请编写一个改进版的求解器。必须保持以下接口：

```python
def solve(instance: dict, time_limit: float) -> dict:
    """
    Args:
        instance: 问题实例字典，包含 orders, riders, pair_scores, max_riders_per_order, max_orders_per_rider
        time_limit: 时间限制（秒）

    Returns:
        dict: {"assignments": [{"order_id": str, "rider_ids": [str, ...]}, ...]}
    """
```

改进方向建议（任选）：
1. 更好的排序/贪心策略
2. 局部搜索（swap / insert / remove 邻域）
3. 时间预算感知的迭代改进
4. 容量剪枝优化
5. 边际收益评估

**只返回 Python 代码，不要任何解释文字。**
