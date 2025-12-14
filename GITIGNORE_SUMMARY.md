# .gitignore 更新总结

## 快速参考表

### 文件类型决策矩阵

| 文件类型 | 扩展名 | 用途 | 决策 | 原因 |
|---------|--------|------|------|------|
| **Python Pickle** | `.pkl`, `.pickle` | 模型序列化 | ❌ 忽略 | 二进制，可重新生成 |
| **XGBoost 二进制** | `.ubj` | XGBoost 模型 | ❌ 忽略 | 二进制，可重新生成 |
| **scikit-learn** | `.joblib` | 模型序列化 | ❌ 忽略 | 二进制，可重新生成 |
| **Keras/TensorFlow** | `.h5` | 深度学习模型 | ❌ 忽略 | 二进制，可重新生成 |
| **PyTorch** | `.pt`, `.pth` | 深度学习模型 | ❌ 忽略 | 二进制，可重新生成 |
| **ONNX** | `.onnx` | 跨框架模型 | ❌ 忽略 | 二进制，可重新生成 |
| **缓存** | `.cache` | 缓存数据 | ❌ 忽略 | 临时文件 |
| **配置 JSON** | `config.json` | 应用配置 | ✅ 提交 | 源代码的一部分 |
| **IDE 配置** | `.vscode/settings.json` | IDE 设置 | ✅ 提交 | 开发环境配置 |
| **元数据 JSON** | `metadata.json` | 生成的元数据 | ❌ 忽略 | 可重新生成 |
| **项目配置** | `pyproject.toml` | 项目元数据 | ✅ 提交 | 源代码的一部分 |

## 更新的 .gitignore 规则

### 新增规则

```gitignore
# Machine Learning Models & Serialized Data
*.pkl                    # Python pickle 模型
*.pickle                 # Python pickle 模型
*.joblib                 # scikit-learn 模型
*.h5                     # Keras/TensorFlow 模型
*.pt                     # PyTorch 模型
*.pth                    # PyTorch 模型
*.onnx                   # ONNX 模型
*.ubj                    # XGBoost 二进制格式
*.cache                  # 缓存文件

# Generated data files
archive/**/*.json        # archive 中的生成 JSON
archive/**/*.ubj         # archive 中的 ubj 文件
```

## 项目中的具体应用

### 应该忽略的文件位置

```
archive/AutogluonModels/
├── ag-20251209_150826/
│   ├── learner.pkl                    ❌ 忽略
│   ├── predictor.pkl                  ❌ 忽略
│   ├── metadata.json                  ❌ 忽略
│   └── models/
│       ├── CatBoost/model.pkl         ❌ 忽略
│       ├── XGBoost/
│       │   ├── model.pkl              ❌ 忽略
│       │   ├── xgb.ubj                ❌ 忽略
│       │   └── metadata.json          ❌ 忽略
│       └── ...
```

### 应该提交的文件位置

```
configs/
├── data/config.yaml                   ✅ 提交
├── strategy/config.yaml               ✅ 提交
└── default.json                       ✅ 提交

.vscode/
└── settings.json                      ✅ 提交

research/papers/my_project/
└── config.json                        ✅ 提交

pyproject.toml                         ✅ 提交
```

## 为什么这样做？

### 1. 二进制模型文件

**问题**：
- 文件体积大（几 MB 到几 GB）
- 二进制格式，无法进行有意义的 diff
- 每次训练都会重新生成
- Git 不适合存储二进制文件

**解决方案**：
- 使用 `.gitignore` 忽略
- 使用模型管理工具（DVC、MLflow）
- 使用云存储（S3、Azure Blob）

### 2. 配置文件

**为什么提交**：
- 是源代码的一部分
- 定义应用行为
- 需要版本控制以追踪变更
- 文本格式，易于 diff 和 merge

**为什么忽略生成的 JSON**：
- 由程序自动生成
- 可以从源数据重新生成
- 不需要版本控制
- 会导致不必要的 Git 变动

## 清理步骤

### 1. 查看当前状态

```bash
# 查看哪些文件会被忽略
git check-ignore -v *.pkl
git check-ignore -v *.ubj
git check-ignore -v archive/**/*.json

# 查看当前暂存区
git status
```

### 2. 清理已提交的文件

```bash
# 从 Git 历史中删除（但保留本地文件）
git rm --cached "*.pkl"
git rm --cached "*.pickle"
git rm --cached "*.ubj"
git rm --cached "archive/**/*.json"

# 提交更改
git commit -m "Remove binary model files and generated metadata from version control"

# 推送到远程
git push
```

### 3. 验证清理结果

```bash
# 查看待提交的文件
git diff --cached --name-only

# 确保没有二进制文件
git diff --cached --name-only | grep -E "\.(pkl|ubj|json)$"
```

## 模型管理最佳实践

### 方案 1：DVC（推荐用于大文件）

```bash
# 安装 DVC
pip install dvc

# 添加模型到 DVC
dvc add models/model.pkl

# 提交 DVC 文件
git add models/model.pkl.dvc
git commit -m "Add model tracking with DVC"
```

### 方案 2：MLflow（推荐用于实验跟踪）

```python
import mlflow

# 记录模型
mlflow.sklearn.log_model(model, "model")

# 注册模型
mlflow.register_model("runs:/<run_id>/model", "my-model")
```

### 方案 3：Weights & Biases（推荐用于实验管理）

```python
import wandb

# 初始化 W&B
wandb.init(project="my-project")

# 记录模型
wandb.log_model(path="model.pkl", name="xgboost-v1")
```

### 方案 4：Git LFS（用于小到中等文件）

```bash
# 安装 Git LFS
git lfs install

# 跟踪大文件
git lfs track "*.pkl"
git add .gitattributes

# 提交
git add model.pkl
git commit -m "Add model with Git LFS"
```

## 常见问题

### Q1: 为什么 .ubj 文件要忽略？

A: `.ubj` 是 XGBoost 的二进制 JSON 格式，具有以下特点：
- 二进制格式，无法进行有意义的 diff
- 可以从源数据重新训练生成
- 文件体积相对较大
- 不需要版本控制

### Q2: 所有 .json 文件都应该忽略吗？

A: 不是。区分原则：
- ✅ 提交：配置文件、源代码相关的 JSON
- ❌ 忽略：生成的数据、元数据、缓存

### Q3: 如何判断 JSON 文件是否应该提交？

A: 简单判断：
- **配置文件**：手动编写，定义应用行为 → 提交
- **生成文件**：程序输出，记录运行结果 → 忽略

### Q4: 如何恢复已删除的模型文件？

A: 如果需要恢复，可以从 Git 历史中检出：

```bash
# 查看文件历史
git log --all -- "path/to/model.pkl"

# 恢复特定版本
git checkout <commit_hash> -- "path/to/model.pkl"
```

### Q5: 是否应该忽略所有二进制文件？

A: 不一定。只忽略不需要版本控制的二进制文件：
- ✅ 忽略：模型、缓存、临时文件
- ❌ 不忽略：必要的二进制资源（图片、字体等）

## 验证清单

- [ ] 更新了 `.gitignore` 文件
- [ ] 添加了 `.pkl` 忽略规则
- [ ] 添加了 `.ubj` 忽略规则
- [ ] 添加了 `.json` 忽略规则（archive 目录）
- [ ] 运行了 `git rm --cached` 清理已提交的文件
- [ ] 验证了 `git status` 中没有二进制文件
- [ ] 提交并推送了更改
- [ ] 选择了模型管理工具

## 相关文档

- `GITIGNORE_UPDATE.md` - .pkl 文件处理说明
- `BINARY_FILES_GITIGNORE.md` - 二进制文件完整策略
- `.gitignore` - 实际的忽略规则文件

## 总结

✅ **已更新 .gitignore**

**新增规则**：
- 忽略所有二进制模型文件（.pkl, .ubj, .joblib, .h5, .pt, .pth, .onnx）
- 忽略缓存文件（.cache）
- 忽略 archive 目录中的生成 JSON 和 ubj 文件

**保留规则**：
- 提交配置文件（configs/*.json, .vscode/settings.json）
- 提交项目配置（pyproject.toml）
- 提交研究项目配置（research/*/config.json）

**后续建议**：
1. 清理已提交的二进制文件
2. 选择合适的模型管理工具
3. 定期审查 .gitignore 规则

---

**更新日期**：2025-12-14  
**版本**：1.0  
**状态**：✅ 完成
