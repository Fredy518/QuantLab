"""
Qlib 二进制格式写入器单元测试

验证 .bin 格式的正确写入和读取。
"""

import tempfile
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantlab.core.qlib_bin_writer import QlibBinWriter


class TestQlibBinWriter:
    """测试 QlibBinWriter 类"""

    def test_write_instrument_data(self):
        """测试单个股票数据的写入"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            # 创建测试数据（单个股票，多个日期）
            fields = ["open", "high", "low", "close", "volume"]
            dates = pd.date_range("2023-01-01", periods=10)
            
            data_dict = {
                "open": np.random.randn(10) * 10 + 100,
                "high": np.random.randn(10) * 10 + 105,
                "low": np.random.randn(10) * 10 + 95,
                "close": np.random.randn(10) * 10 + 100,
                "volume": np.random.randint(1000000, 10000000, 10),
            }

            df = pd.DataFrame(data_dict, index=dates)
            
            # 写入二进制文件（使用 Qlib 标准列式存储）
            writer = QlibBinWriter(output_dir)
            writer.write_instrument_data("sh600000", df, fields)

            # 验证文件结构：features/sh600000/<field>.bin
            expected_bin_files = [
                output_dir / "features" / "sh600000" / f"{field}.bin"
                for field in fields
            ]
            
            for bin_file in expected_bin_files:
                assert bin_file.exists(), f"应该生成 {bin_file}"
                # 验证文件大小（10 个 float32 = 40 字节）
                assert bin_file.stat().st_size == 10 * 4, f"文件大小应为 40 字节"

    def test_binary_format_correctness(self):
        """测试二进制格式的数据正确性"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            # 创建已知的测试数据（3 个日期）
            fields = ["open", "close", "volume"]
            dates = pd.date_range("2023-01-01", periods=3)
            test_data = {
                "open": [100.0, 101.0, 102.0],
                "close": [101.0, 102.0, 103.0],
                "volume": [1000000, 1100000, 1200000],
            }
            df = pd.DataFrame(test_data, index=dates)

            # 写入单个股票数据
            writer = QlibBinWriter(output_dir)
            writer.write_instrument_data("sh600000", df, fields)

            # 验证每个字段对应一个 .bin 文件
            bin_files = sorted(output_dir.glob("features/sh600000/*.bin"))
            assert len(bin_files) == 3, f"应该有 3 个 bin 文件（open/close/volume），实际: {len(bin_files)}"

            # 直接读取二进制文件并验证数据
            for field, expected_values in [
                ("open", [100.0, 101.0, 102.0]),
                ("close", [101.0, 102.0, 103.0]),
                ("volume", [1000000.0, 1100000.0, 1200000.0]),
            ]:
                bin_file = output_dir / "features" / "sh600000" / f"{field}.bin"
                assert bin_file.exists(), f"文件 {bin_file} 应该存在"
                
                # 读取二进制数据并验证（float32）
                data = np.fromfile(bin_file, dtype=np.float32)
                assert len(data) == 3, f"字段 {field} 应有 3 个值"
                np.testing.assert_array_almost_equal(
                    data, np.array(expected_values, dtype=np.float32), decimal=4
                )

    def test_binary_file_format_structure(self):
        """测试二进制文件的格式结构"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            # 创建简单数据（一个日期，两个字段）
            fields = ["open", "close"]
            df = pd.DataFrame(
                {"open": [100.0], "close": [101.0]},
                index=pd.DatetimeIndex(["2023-01-01"], name="date")
            )

            # 写入
            writer = QlibBinWriter(output_dir)
            writer.write_instrument_data("sh600000", df, fields)

            # 验证文件结构（features/sh600000/open.bin 和 close.bin）
            open_file = output_dir / "features" / "sh600000" / "open.bin"
            close_file = output_dir / "features" / "sh600000" / "close.bin"
            
            assert open_file.exists(), "open.bin 应该存在"
            assert close_file.exists(), "close.bin 应该存在"
            
            # 读取并验证数据
            open_data = np.fromfile(open_file, dtype=np.float32)
            close_data = np.fromfile(close_file, dtype=np.float32)
            
            assert len(open_data) == 1, "open.bin 应有 1 个值"
            assert len(close_data) == 1, "close.bin 应有 1 个值"
            np.testing.assert_almost_equal(open_data[0], 100.0, decimal=4)
            np.testing.assert_almost_equal(close_data[0], 101.0, decimal=4)

    def test_missing_fields_handling(self):
        """测试缺失字段的处理"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            # 创建不包含所有字段的数据
            fields = ["open", "close", "volume", "vwap"]
            df = pd.DataFrame(
                {"open": [100.0], "close": [101.0], "vwap": [100.5]},
                index=pd.DatetimeIndex(["2023-01-01"], name="date")
            )

            # 写入（volume 字段缺失，会被填充为 NaN）
            writer = QlibBinWriter(output_dir)
            writer.write_instrument_data("sh600000", df, fields)

            # 验证所有字段的 .bin 文件都被生成（缺失字段用 NaN 填充）
            for field in fields:
                bin_file = output_dir / "features" / "sh600000" / f"{field}.bin"
                assert bin_file.exists(), f"字段 {field} 对应的 .bin 文件应该存在"
                
                # 读取数据
                data = np.fromfile(bin_file, dtype=np.float32)
                assert len(data) == 1, f"字段 {field} 应有 1 个值"
                
                # volume 应该是 NaN
                if field == "volume":
                    assert np.isnan(data[0]), f"缺失的字段 {field} 应填充为 NaN"
                # 存在的字段应有有效值
                elif field in ["open", "close", "vwap"]:
                    assert not np.isnan(data[0]), f"字段 {field} 应有有效值"

    def test_multiple_instruments(self):
        """测试多个股票的处理"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            # 创建多个股票的数据
            fields = ["open", "high", "low", "close", "volume"]
            dates = pd.date_range("2000-01-01", periods=100)
            instruments = ["sh600000", "sh600001", "sh600002"]

            writer = QlibBinWriter(output_dir)
            
            # 为每个股票写入数据
            for inst in instruments:
                data_dict = {
                    "open": np.random.randn(100) * 10 + 100,
                    "high": np.random.randn(100) * 10 + 105,
                    "low": np.random.randn(100) * 10 + 95,
                    "close": np.random.randn(100) * 10 + 100,
                    "volume": np.random.randint(1000000, 10000000, 100),
                }
                df = pd.DataFrame(data_dict, index=dates)
                writer.write_instrument_data(inst, df, fields)

            # 验证生成的目录结构：features/<instrument>/<field>.bin
            for inst in instruments:
                inst_dir = output_dir / "features" / inst
                assert inst_dir.exists(), f"应该为 {inst} 创建目录"
                
                for field in fields:
                    bin_file = inst_dir / f"{field}.bin"
                    assert bin_file.exists(), f"应该为 {inst}/{field} 创建 .bin 文件"
                    
                    # 验证数据量
                    data = np.fromfile(bin_file, dtype=np.float32)
                    assert len(data) == 100, f"{inst}/{field} 应有 100 个值"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
