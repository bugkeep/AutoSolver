改进下面的求解器。它会处理配送订单-骑手分配问题。

数据结构说明：
- instance 有 orders, riders, pair_scores (含 order_id, rider_id, score, accept_prob)
- max_riders_per_order / max_orders_per_rider 是容量限制

优化目标：
1. 最大化分配的订单数
2. 最小化总分

当前求解器：
```python
{{parent_code}}
```

评测结果：accepted={{accepted_count}}, score={{total_score}}, {{passed}}/{{total_cases}} 通过

示例输入：
```json
{{example_case}}
```

写一个更好的 solve(instance, time_limit) 函数。返回 {"assignments": [{"order_id": "o1", "rider_ids": ["r1"]}]}。

只返回代码，不要解释。
