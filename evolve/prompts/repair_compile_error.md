你是一位 Python 调试专家。下面这段求解器代码无法运行。

## 错误信息

```
{{error_message}}
```

## 有问题的求解器代码

```python
{{solver_code}}
```

## 示例输入（用于理解数据结构）

```json
{{example_case}}
```

## 要求

修复代码使其可以正常运行。必须保持以下接口不变：

```python
def solve(instance: dict, time_limit: float) -> dict:
    """
    Args:
        instance: 问题实例字典
        time_limit: 时间限制（秒）
    Returns:
        dict: {"assignments": [{"order_id": str, "rider_ids": [str, ...]}, ...]}
    """
```

**只返回修复后的完整 Python 代码，不要任何解释文字。**
