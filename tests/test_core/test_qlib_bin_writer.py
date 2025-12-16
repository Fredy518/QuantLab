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

from quantlab.core.qlib_bin_writer import QlibBinReader, QlibBinWriter


class TestQlibBinWriter:
    """测试 QlibBinWriter 类"""

    def test_write_and_read_bin_file(self):
        """测试二进制文件写入和读取"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            # 创建测试数据
            fields = ["open", "high", "low", "close", "volume"]
            dates = pd.date_range("2023-01-01", periods=10)
            instruments = ["SH600000", "SZ000001"]

            data_dict = {
                "open": np.random.randn(20) * 10 + 100,
                "high": np.random.randn(20) * 10 + 105,
                "low": np.random.randn(20) * 10 + 95,
                "close": np.random.randn(20) * 10 + 100,
                "volume": np.random.randint(1000000, 10000000, 20),
            }

            index = pd.MultiIndex.from_product(
                [dates, instruments], names=["date", "instrument"]
            )
            df = pd.DataFrame(data_dict, index=index)

            # 写入二进制文件
            writer = QlibBinWriter(output_dir, fields=fields)
            writer.write_data(df)

            # 验证文件结构
            bin_files = list(output_dir.glob("*/*.bin"))
            assert len(bin_files) > 0, "应该生成 .bin 文件"

            # 读取并验证
            for bin_file in bin_files:
                field_names, read_df = QlibBinReader.read_bin_file(bin_file)
                assert field_names == fields
                assert len(read_df) > 0
                # 验证列名
                for field in fields:
                    assert field in read_df.columns

    def test_binary_format_correctness(self):
        """测试二进制格式的数据正确性"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            # 创建已知的测试数据（3 个日期）
            fields = ["open", "close", "volume"]
            test_data = {
                "open": [100.0, 101.0, 102.0],
                "close": [101.0, 102.0, 103.0],
                "volume": [1000000, 1100000, 1200000],
            }
            index = pd.MultiIndex.from_product(
                [pd.date_range("2023-01-01", periods=3), ["SH600000"]],
                names=["date", "instrument"],
            )
            df = pd.DataFrame(test_data, index=index)

            # 写入
            writer = QlibBinWriter(output_dir, fields=fields)
            writer.write_data(df)

            # 读取所有 bin 文件并验证
            bin_files = sorted(output_dir.glob("*/*.bin"))
            assert len(bin_files) == 3, f"应该有 3 个 bin 文件，实际: {len(bin_files)}"

            # 验证每个文件的内容
            for i, bin_file in enumerate(bin_files):
                field_names, read_df = QlibBinReader.read_bin_file(bin_file)

                # 每个文件应该有 1 行（每个日期一个文件）
                assert len(read_df) == 1
                assert "open" in read_df.columns
                assert "close" in read_df.columns
                assert "volume" in read_df.columns

                # 验证数据值（float32 精度）
                expected_open = [100.0, 101.0, 102.0][i]
                expected_close = [101.0, 102.0, 103.0][i]
                np.testing.assert_almost_equal(
                    read_df["open"].values[0], expected_open, decimal=5
                )
                np.testing.assert_almost_equal(
                    read_df["close"].values[0], expected_close, decimal=5
                )

    def test_binary_file_format_structure(self):
        """测试二进制文件的格式结构"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            # 创建简单数据
            fields = ["open", "close"]
            index = pd.MultiIndex.from_tuples(
                [(pd.Timestamp("2023-01-01"), "SH600000")],
                names=["date", "instrument"],
            )
            df = pd.DataFrame({"open": [100.0], "close": [101.0]}, index=index)

            # 写入
            writer = QlibBinWriter(output_dir, fields=fields)
            writer.write_data(df)

            # 直接检查二进制文件结构
            bin_file = list(output_dir.glob("*/*.bin"))[0]
            with open(bin_file, "rb") as f:
                # 检查魔数
                magic = f.read(4)
                assert magic == b"QLIB", f"魔数应为 QLIB，收到: {magic}"

                # 检查版本
                version_byte = f.read(1)
                assert version_byte == b"\x01", "版本应为 1"

    def test_missing_fields_handling(self):
        """测试缺失字段的处理"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            # 创建不包含所有字段的数据
            fields = ["open", "close", "volume", "vwap"]
            index = pd.MultiIndex.from_tuples(
                [(pd.Timestamp("2023-01-01"), "SH600000")],
                names=["date", "instrument"],
            )
            df = pd.DataFrame(
                {"open": [100.0], "close": [101.0], "vwap": [100.5]}, index=index
            )

            # 写入（volume 字段缺失）
            writer = QlibBinWriter(output_dir, fields=fields)
            writer.write_data(df)

            # 读取
            bin_file = list(output_dir.glob("*/*.bin"))[0]
            field_names, read_df = QlibBinReader.read_bin_file(bin_file)

            # 应该只包含存在的字段
            assert "open" in field_names
            assert "close" in field_names
            assert "vwap" in field_names
            assert "volume" not in field_names

    def test_large_dataset(self):
        """测试大数据集的处理"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            # 创建大数据集
            fields = ["open", "high", "low", "close", "volume"]
            dates = pd.date_range("2000-01-01", periods=1000)
            instruments = [f"SH60{i:04d}" for i in range(100)]

            data_dict = {
                "open": np.random.randn(100000) * 10 + 100,
                "high": np.random.randn(100000) * 10 + 105,
                "low": np.random.randn(100000) * 10 + 95,
                "close": np.random.randn(100000) * 10 + 100,
                "volume": np.random.randint(1000000, 10000000, 100000),
            }

            index = pd.MultiIndex.from_product(
                [dates, instruments], names=["date", "instrument"]
            )
            df = pd.DataFrame(data_dict, index=index)

            # 写入
            writer = QlibBinWriter(output_dir, fields=fields)
            writer.write_data(df)

            # 验证生成的文件数量
            bin_files = list(output_dir.glob("*/*.bin"))
            assert len(bin_files) > 0

            # 随机读取一个文件验证
            field_names, read_df = QlibBinReader.read_bin_file(bin_files[0])
            assert len(read_df) > 0
            assert all(f in read_df.columns for f in field_names)


class TestQlibBinReader:
    """测试 QlibBinReader 类"""

    def test_invalid_magic_number(self):
        """测试无效的魔数处理"""
        with tempfile.TemporaryDirectory() as tmpdir:
            bin_file = Path(tmpdir) / "invalid.bin"
            # 写入无效的魔数
            bin_file.write_bytes(b"XXXX" + b"\x01" + b"\x00" * 100)

            # 应该抛出异常
            with pytest.raises(ValueError, match="无效的二进制格式"):
                QlibBinReader.read_bin_file(bin_file)

    def test_unsupported_version(self):
        """测试不支持的版本号"""
        with tempfile.TemporaryDirectory() as tmpdir:
            bin_file = Path(tmpdir) / "invalid_version.bin"
            # 写入不支持的版本
            bin_file.write_bytes(b"QLIB" + b"\x02" + b"\x00" * 100)

            # 应该抛出异常
            with pytest.raises(ValueError, match="不支持的版本"):
                QlibBinReader.read_bin_file(bin_file)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
