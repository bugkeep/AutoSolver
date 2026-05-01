你是一位算法调试专家。下面这段求解器代码能运行，但输出了不合法的分配方案。

## 验证错误

```
{{validation_errors}}
```

## 有问题的求解器代码

```python
{{solver_code}}
```

## 示例输入

```json
{{example_case}}
```

## 约束条件回顾

1. 每个订单分配的骑手数量不超过 `max_riders_per_order`
2. 每个骑手分配的订单数量不超过 `max_orders_per_rider`
3. 每个 (order_id, rider_id) 必须在 `pair_scores` 中存在
4. 不允许同一个骑手被重复分配给同一个订单

## 要求

修复代码使其输出合法的分配方案。

**只返回修复后的完整 Python 代码，不要任何解释文字。**
