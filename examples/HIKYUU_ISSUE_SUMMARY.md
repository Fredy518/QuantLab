# Hikyuu 初始化与 StockManager 常见问题说明

本文件总结在使用 `hikyuu`（尤其是直接 `import hikyuu as hku`）时最常见的初始化/访问问题，以及推荐的解决方式。

## 现象

- 仅执行 `import hikyuu as hku` 后，后续访问 `hku.StockManager.instance()` / `hku.sm` / 读取 K 线时出现异常或行为不一致。
- 运行测试时控制台出现类似：
  - `Initialize hikyuu ...`
  - `Quit Hikyuu system!`

## 原因（简述）

`hikyuu` 的完整初始化通常需要显式调用初始化入口（例如 `load_hikyuu()` / `init_hikyuu()` 或交互式入口的初始化流程），仅 `import hikyuu` 并不总是等价于完成全部底层初始化（配置、驱动、StockManager 等）。

## 推荐用法

### 1) 优先通过 QuantLab 的 `HikyuuProvider`

`HikyuuProvider` 会在初始化时尝试完成必要的 `hikyuu` 初始化，并使用环境变量 `HIKYUU_DATA_DIR` 指定 store 路径（只读模式）。

参见：`src/quantlab/data/providers/hikyuu.py`

### 2) 直接使用 hikyuu 时，先确保完成初始化

如果你确实要直接调用 `hikyuu` API，建议：

```python
import os
import hikyuu as hku

os.environ["HIKYUU_DATA_DIR"] = r"/path/to/hikyuu/store"
hku.load_hikyuu()  # 或 hku.init_hikyuu(...)

# 两种写法都常见（取决于版本/入口）
sm = getattr(hku, "sm", None) or hku.StockManager.instance()
```

其中这行用于兼容不同入口/版本：

```python
sm = getattr(hku, "sm", None) or hku.StockManager.instance()
```

## 备注

- 测试过程中出现 `Initialize/quit` 日志通常意味着某些测试或模块确实导入并初始化了 hikyuu；如果不希望在单元测试里看到该输出，需要进一步做“可选依赖的惰性导入”或将相关测试标记为 `integration` 并在默认 test run 中跳过。
