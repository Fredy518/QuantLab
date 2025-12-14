# 二进制文件和 JSON 文件的 .gitignore 策略

## 问题分析

项目中出现了大量的 `.pkl`、`.ubj` 和 `.json` 文件，需要明确哪些应该被忽略。

## 文件类型说明

### 1. .pkl 文件（Python Pickle）

**格式**：Python 序列化格式  
**用途**：存储 Python 对象（模型、数据结构等）  
**大小**：通常较大（几 MB 到几 GB）  
**版本控制**：❌ 不适合

**示例**：
```
archive/AutogluonModels/ag-20251209_150826/
├── learner.pkl
├── predictor.pkl
└── models/
    ├── CatBoost/model.pkl
    ├── XGBoost/model.pkl
    └── ...
```

**决策**：✅ **应该忽略**
- 二进制格式，无法进行有意义的 diff
- 文件体积大
- 每次训练都会重新生成

### 2. .ubj 文件（Universal Binary JSON）

**格式**：XGBoost 使用的二进制 JSON 格式  
**用途**：存储 XGBoost 模型的二进制表示  
**大小**：通常较小（几 MB）  
**版本控制**：❌ 不适合

**示例**：
```
archive/AutogluonModels/ag-20251209_150837/models/XGBoost/xgb.ubj
```

**决策**：✅ **应该忽略**
- 二进制格式，无法进行有意义的 diff
- 是模型文件的一部分
- 可以从源数据重新训练生成

### 3. .json 文件（JSON）

**格式**：文本格式的 JSON  
**用途**：配置、元数据、数据  
**大小**：通常较小  
**版本控制**：⚠️ **需要区分**

**决策**：需要按用途区分

#### 3.1 应该提交的 .json 文件 ✅

```
✅ configs/                    # 配置文件
✅ .vscode/settings.json       # IDE 配置
✅ pyproject.toml              # 项目配置
✅ src/quantlab/*/config.json  # 应用配置
✅ research/*/config.json      # 研究项目配置
✅ run_meta.json               # 运行元数据（源代码生成）
```

**原因**：
- 这些是源代码的一部分
- 需要版本控制以追踪配置变更
- 文本格式，易于 diff 和 merge

#### 3.2 应该忽略的 .json 文件 ❌

```
❌ archive/AutogluonModels/**/*.json    # 模型元数据
❌ outputs/**/*.json                    # 运行输出
❌ data/**/*.json                       # 生成的数据
❌ .hypothesis/**/*.json                # 测试缓存
❌ node_modules/**/*.json               # 依赖文件
```

**原因**：
- 这些是生成的文件
- 可以从源数据重新生成
- 不需要版本控制

## 更新的 .gitignore 规则

### 新增规则

```gitignore
# ========================================
# Machine Learning Models & Serialized Data
# ========================================
# Pickle files (serialized Python objects - often very large)
*.pkl
*.pickle

# Model files
*.joblib
*.h5
*.pt
*.pth
*.onnx

# XGBoost binary format (Universal Binary JSON)
*.ubj

# Cache files
*.cache

# Generated data files (but NOT configuration/metadata JSON)
# Note: .json files in archive/AutogluonModels/ are model metadata and should be ignored
# But .json files in configs/ and other source directories should be committed
archive/**/*.json
archive/**/*.ubj
```

### 规则说明

| 规则 | 目的 | 覆盖范围 |
|------|------|---------|
| `*.pkl` | 忽略所有 pickle 文件 | 全局 |
| `*.pickle` | 忽略所有 pickle 文件 | 全局 |
| `*.joblib` | 忽略 scikit-learn 模型 | 全局 |
| `*.h5` | 忽略 Keras/TensorFlow 模型 | 全局 |
| `*.pt` / `*.pth` | 忽略 PyTorch 模型 | 全局 |
| `*.onnx` | 忽略 ONNX 模型 | 全局 |
| `*.ubj` | 忽略 XGBoost 二进制格式 | 全局 |
| `*.cache` | 忽略缓存文件 | 全局 |
| `archive/**/*.json` | 忽略 archive 中的 JSON | archive 目录 |
| `archive/**/*.ubj` | 忽略 archive 中的 ubj | archive 目录 |

## 项目中的具体情况

### AutoGluon 模型文件

```
archive/AutogluonModels/ag-20251209_150826/
├── learner.pkl                          ❌ 忽略
├── predictor.pkl                        ❌ 忽略
├── metadata.json                        ❌ 忽略（生成的元数据）
└── models/
    ├── CatBoost/
    │   ├── model.pkl                    ❌ 忽略
    │   └── metadata.json                ❌ 忽略
    ├── XGBoost/
    │   ├── model.pkl                    ❌ 忽略
    │   ├── xgb.ubj                      ❌ 忽略
    │   └── metadata.json                ❌ 忽略
    └── ...
```

### 配置文件

```
configs/
├── data/
│   └── config.yaml                      ✅ 提交
├── strategy/
│   └── config.yaml                      ✅ 提交
└── default.json                         ✅ 提交

.vscode/
└── settings.json                        ✅ 提交

research/papers/my_project/
└── config.json                          ✅ 提交
```

## 最佳实践

### 1. 配置文件管理

**应该提交**：
```json
{
  "model_type": "xgboost",
  "parameters": {
    "max_depth": 5,
    "learning_rate": 0.1
  }
}
```

**应该忽略**：
```json
{
  "model_path": "/path/to/model.pkl",
  "training_date": "2025-12-14",
  "accuracy": 0.95
}
```

### 2. 元数据管理

对于生成的元数据，建议：

```python
# 保存为 YAML 或 JSON（但在 .gitignore 中忽略）
import json
from datetime import datetime

metadata = {
    "model_type": "XGBoost",
    "training_date": datetime.now().isoformat(),
    "accuracy": 0.95,
    "parameters": {...}
}

with open("model_metadata.json", "w") as f:
    json.dump(metadata, f, indent=2)
```

### 3. 模型版本管理

建议使用专门的工具：

```bash
# 使用 DVC（Data Version Control）
dvc add models/model.pkl
git add models/model.pkl.dvc

# 使用 MLflow
mlflow models log-model --model-uri runs:/<run_id>/model

# 使用 Weights & Biases
wandb.log_model(path="model.pkl", name="xgboost-v1")
```

## 清理已提交的文件

如果这些文件已经被提交到 Git，需要清理：

```bash
# 从 Git 历史中删除（但保留本地文件）
git rm --cached "*.pkl"
git rm --cached "*.ubj"
git rm --cached "archive/**/*.json"

# 提交更改
git commit -m "Remove binary model files and generated metadata from version control"

# 推送到远程
git push
```

## 验证 .gitignore

```bash
# 检查哪些文件会被忽略
git check-ignore -v *.pkl
git check-ignore -v *.ubj
git check-ignore -v archive/**/*.json

# 查看当前暂存区中的文件
git status

# 查看会被提交的文件
git diff --cached --name-only
```

## 常见问题

### Q1: 为什么要忽略 .ubj 文件？

A: `.ubj` 是 XGBoost 的二进制格式，具有以下特点：
- 二进制格式，无法进行有意义的 diff
- 可以从源数据重新训练生成
- 文件体积相对较大
- 不需要版本控制

### Q2: 所有 .json 文件都应该忽略吗？

A: 不是。区分原则：
- ✅ 提交：配置文件、源代码相关的 JSON
- ❌ 忽略：生成的数据、元数据、缓存

### Q3: 如何区分配置文件和生成的 JSON？

A: 简单判断：
- **配置文件**：手动编写，定义应用行为
- **生成文件**：程序输出，记录运行结果

### Q4: 如何管理模型版本？

A: 建议方案：
1. **小模型**（< 100 MB）：使用 Git LFS
2. **中等模型**（100 MB - 1 GB）：使用 DVC
3. **大模型**（> 1 GB）：使用云存储 + 元数据

## 总结

✅ **更新的 .gitignore 策略**

| 文件类型 | 决策 | 原因 |
|---------|------|------|
| `.pkl` | ❌ 忽略 | 二进制模型文件 |
| `.ubj` | ❌ 忽略 | XGBoost 二进制格式 |
| `.json`（配置） | ✅ 提交 | 源代码的一部分 |
| `.json`（生成） | ❌ 忽略 | 可重新生成 |

**建议**：
1. 更新 `.gitignore` 添加新规则
2. 清理已提交的二进制文件
3. 使用模型管理工具管理模型版本
4. 定期审查 `.gitignore` 规则

---

**更新日期**：2025-12-14  
**版本**：1.0  
**状态**：✅ 完成
