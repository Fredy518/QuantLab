"""
Alpha 因子元数据定义

本模块定义 AlphaMetadata dataclass，用于记录因子的元信息，
包括名称、描述、参数、预期 IC 范围、适用频率等。
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Tuple, Optional, Any


@dataclass
class AlphaMetadata:
    """
    Alpha 因子元数据
    
    用于记录因子的完整信息，支持因子库管理、评估和文档生成。
    
    Attributes:
        name: 因子名称（英文，用于标识）
        description: 因子描述（中文或英文）
        parameters: 因子参数定义，格式为 {参数名: {type, default, description}}
        expected_ic_range: 预期 IC 范围，格式为 (min_ic, max_ic)
        applicable_frequencies: 适用频率列表，如 ["daily", "weekly", "monthly"]
        reference: 参考文献或论文链接
        author: 因子作者
        created_at: 创建日期（ISO 格式字符串或 datetime 对象）
        tags: 因子标签，用于分类和搜索
        notes: 额外说明或注意事项
    """
    
    name: str
    """因子名称，例如 'Momentum', 'RSI', 'MACD'"""
    
    description: str
    """因子详细描述，说明计算方法和含义"""
    
    parameters: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    """
    因子参数定义
    
    格式示例：
    {
        "periods": {
            "type": "int",
            "default": 20,
            "description": "计算周期（天数）"
        },
        "method": {
            "type": "str",
            "default": "simple",
            "description": "计算方法：simple 或 exponential"
        }
    }
    """
    
    expected_ic_range: Tuple[float, float] = (0.0, 0.1)
    """
    预期 IC 范围
    
    格式：(min_ic, max_ic)
    例如：(0.01, 0.10) 表示预期 IC 在 1% 到 10% 之间
    用于评估因子质量和异常检测

    注意：IC 本身通常位于 [-1, 1]，并不保证为正数（因子可能为反向因子）。
    """
    
    applicable_frequencies: List[str] = field(default_factory=lambda: ["daily"])
    """
    适用频率列表
    
    可选值：["daily", "weekly", "monthly"]
    表示因子可用于哪些频率的数据
    """
    
    reference: Optional[str] = None
    """
    参考文献或论文链接
    
    例如：
    - "https://example.com/paper.pdf"
    - "Fama & French (1993)"
    - "Jegadeesh & Titman (1993)"
    """
    
    author: Optional[str] = None
    """因子实现者或原始作者"""
    
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    """
    创建日期（ISO 格式）
    
    例如：'2024-01-15T10:30:00'
    """
    
    tags: List[str] = field(default_factory=list)
    """
    因子标签，用于分类和搜索
    
    例如：["momentum", "technical", "short-term"]
    """
    
    notes: Optional[str] = None
    """
    额外说明或注意事项
    
    例如：
    - "避免 lookahead bias，仅使用历史数据"
    - "需要至少 20 天的历史数据"
    - "在高波动率环境下表现不稳定"
    """
    
    def __post_init__(self):
        """
        初始化后的验证
        
        检查元数据的有效性
        """
        # 验证 IC 范围
        if not (-1 <= self.expected_ic_range[0] <= self.expected_ic_range[1] <= 1):
            raise ValueError(
                f"expected_ic_range 必须在 [-1, 1] 范围内，"
                f"且 min_ic <= max_ic，当前值：{self.expected_ic_range}"
            )
        
        # 验证频率
        valid_freqs = {"daily", "weekly", "monthly"}
        invalid_freqs = set(self.applicable_frequencies) - valid_freqs
        if invalid_freqs:
            raise ValueError(
                f"applicable_frequencies 包含无效值：{invalid_freqs}，"
                f"有效值为：{valid_freqs}"
            )
        
        # 确保 created_at 是字符串格式
        if isinstance(self.created_at, datetime):
            self.created_at = self.created_at.isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        """
        将元数据转换为字典
        
        Returns:
            包含所有元数据的字典
        """
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
            "expected_ic_range": self.expected_ic_range,
            "applicable_frequencies": self.applicable_frequencies,
            "reference": self.reference,
            "author": self.author,
            "created_at": self.created_at,
            "tags": self.tags,
            "notes": self.notes,
        }
    
    def __str__(self) -> str:
        """返回元数据的可读字符串表示"""
        lines = [
            f"因子名称: {self.name}",
            f"描述: {self.description}",
            f"作者: {self.author or '未指定'}",
            f"创建日期: {self.created_at}",
            f"预期 IC 范围: {self.expected_ic_range[0]:.4f} - {self.expected_ic_range[1]:.4f}",
            f"适用频率: {', '.join(self.applicable_frequencies)}",
        ]
        
        if self.reference:
            lines.append(f"参考文献: {self.reference}")
        
        if self.tags:
            lines.append(f"标签: {', '.join(self.tags)}")
        
        if self.notes:
            lines.append(f"备注: {self.notes}")
        
        if self.parameters:
            lines.append("参数:")
            for param_name, param_info in self.parameters.items():
                default = param_info.get("default", "无默认值")
                desc = param_info.get("description", "无描述")
                lines.append(f"  - {param_name} (默认: {default}): {desc}")
        
        return "\n".join(lines)
