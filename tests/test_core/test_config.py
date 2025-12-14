"""
测试配置加载功能
"""

import pytest
import tempfile
import json
from pathlib import Path
from unittest.mock import patch

# 设置导入路径
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from quantlab.core.config import (
    ConfigLoader, load_config, merge_configs, 
    get_nested_value, set_nested_value,
    ConfigNotFoundError, ConfigParseError
)


class TestConfigLoader:
    """配置加载器测试"""
    
    def test_load_yaml_config(self):
        """测试加载 YAML 配置文件"""
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "test_config.yaml"
            yaml_content = """
model:
  name: "test_model"
  params:
    learning_rate: 0.01
    batch_size: 32
data:
  source: "alphadb"
  features: ["close", "volume"]
"""
            config_file.write_text(yaml_content, encoding='utf-8')
            
            config = ConfigLoader.load_config(config_file)
            
            assert isinstance(config, dict)
            assert config["model"]["name"] == "test_model"
            assert config["model"]["params"]["learning_rate"] == 0.01
            assert config["data"]["source"] == "alphadb"
            assert config["data"]["features"] == ["close", "volume"]
    
    def test_load_json_config(self):
        """测试加载 JSON 配置文件"""
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "test_config.json"
            config_data = {
                "strategy": {
                    "name": "momentum",
                    "params": {
                        "lookback": 20,
                        "threshold": 0.02
                    }
                },
                "backtest": {
                    "start_date": "2020-01-01",
                    "end_date": "2023-12-31"
                }
            }
            config_file.write_text(json.dumps(config_data, indent=2), encoding='utf-8')
            
            config = ConfigLoader.load_config(config_file)
            
            assert isinstance(config, dict)
            assert config["strategy"]["name"] == "momentum"
            assert config["strategy"]["params"]["lookback"] == 20
            assert config["backtest"]["start_date"] == "2020-01-01"
    
    def test_auto_detect_config_type(self):
        """测试自动检测配置文件类型"""
        with tempfile.TemporaryDirectory() as temp_dir:
            # 测试 YAML 文件
            yaml_file = Path(temp_dir) / "test.yml"
            yaml_file.write_text("test: value", encoding='utf-8')
            
            config = ConfigLoader.load_config(yaml_file, config_type="auto")
            assert config["test"] == "value"
            
            # 测试 JSON 文件
            json_file = Path(temp_dir) / "test.json"
            json_file.write_text(json.dumps({"test": "value"}), encoding='utf-8')
            
            config = ConfigLoader.load_config(json_file, config_type="auto")
            assert config["test"] == "value"
    
    def test_config_not_found_error(self):
        """测试配置文件不存在时的错误处理"""
        with pytest.raises(ConfigNotFoundError):
            ConfigLoader.load_config("nonexistent_config.yaml")
    
    def test_invalid_yaml_config(self):
        """测试无效 YAML 配置的错误处理"""
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "invalid.yaml"
            config_file.write_text("invalid: yaml: content: [", encoding='utf-8')  # 无效的 YAML
            
            with pytest.raises(ConfigParseError):
                ConfigLoader.load_config(config_file)
    
    def test_invalid_json_config(self):
        """测试无效 JSON 配置的错误处理"""
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "invalid.json"
            config_file.write_text('{"invalid": json,}', encoding='utf-8')  # 无效的 JSON
            
            with pytest.raises(ConfigParseError):
                ConfigLoader.load_config(config_file)
    
    def test_non_dict_config(self):
        """测试非字典类型配置的错误处理"""
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "list.yaml"
            config_file.write_text("- item1\n- item2", encoding='utf-8')  # YAML 列表而非字典
            
            with pytest.raises(ConfigParseError):
                ConfigLoader.load_config(config_file)
    
    def test_merge_configs_basic(self):
        """测试基本配置合并"""
        base = {
            "a": 1,
            "b": {"x": 1, "y": 2},
            "c": [1, 2, 3]
        }
        
        override = {
            "b": {"x": 10, "z": 3},
            "d": 4
        }
        
        result = ConfigLoader.merge_configs(base, override)
        
        # 检查合并结果
        assert result["a"] == 1  # 保持原值
        assert result["b"]["x"] == 10  # 被覆盖
        assert result["b"]["y"] == 2  # 保持原值
        assert result["b"]["z"] == 3  # 新增
        assert result["c"] == [1, 2, 3]  # 保持原值
        assert result["d"] == 4  # 新增
    
    def test_merge_configs_shallow(self):
        """测试浅合并"""
        base = {"nested": {"a": 1, "b": 2}}
        override = {"nested": {"a": 10}}
        
        # 浅合并会完全替换嵌套字典
        result = ConfigLoader.merge_configs(base, override, deep=False)
        assert result["nested"] == {"a": 10}  # 完全替换
    
    def test_get_nested_value(self):
        """测试获取嵌套配置值"""
        config = {
            "model": {
                "params": {
                    "learning_rate": 0.01,
                    "batch_size": 32
                }
            },
            "data": {
                "source": "alphadb"
            }
        }
        
        # 测试存在的路径
        assert ConfigLoader.get_nested_value(config, "model.params.learning_rate") == 0.01
        assert ConfigLoader.get_nested_value(config, "data.source") == "alphadb"
        assert ConfigLoader.get_nested_value(config, "model.params.batch_size") == 32
        
        # 测试不存在的路径
        assert ConfigLoader.get_nested_value(config, "model.nonexistent") is None
        assert ConfigLoader.get_nested_value(config, "model.params.nonexistent", "default") == "default"
    
    def test_set_nested_value(self):
        """测试设置嵌套配置值"""
        config = {"existing": {"key": "value"}}
        
        # 设置现有路径
        ConfigLoader.set_nested_value(config, "existing.key", "new_value")
        assert config["existing"]["key"] == "new_value"
        
        # 设置新路径
        ConfigLoader.set_nested_value(config, "new.nested.path", "test_value")
        assert config["new"]["nested"]["path"] == "test_value"
        
        # 覆盖非字典值
        ConfigLoader.set_nested_value(config, "existing.key.deep", "deep_value")
        assert config["existing"]["key"]["deep"] == "deep_value"


class TestConvenienceFunctions:
    """测试便捷函数"""
    
    def test_load_config_function(self):
        """测试 load_config 便捷函数"""
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "test.yaml"
            config_file.write_text("test: value", encoding='utf-8')
            
            config = load_config(config_file)
            assert config["test"] == "value"
    
    def test_merge_configs_function(self):
        """测试 merge_configs 便捷函数"""
        base = {"a": 1}
        override = {"b": 2}
        
        result = merge_configs(base, override)
        assert result == {"a": 1, "b": 2}
    
    def test_nested_value_functions(self):
        """测试嵌套值操作便捷函数"""
        config = {"nested": {"key": "value"}}
        
        # 测试获取
        value = get_nested_value(config, "nested.key")
        assert value == "value"
        
        # 测试设置
        set_nested_value(config, "new.path", "new_value")
        assert config["new"]["path"] == "new_value"