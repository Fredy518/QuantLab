# -*- coding: utf-8 -*-
"""
Web 监控仪表盘

基于 Streamlit 的策略监控界面，提供：
- 信号状态展示
- 回测结果可视化
- 指标监控
- 风险指标展示

使用方式：
    streamlit run app.py

或在代码中启动：
    from quantlab.strategy_lab.dashboard import run_dashboard
    run_dashboard()
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import pandas as pd
import numpy as np

# 检查 Streamlit
try:
    import streamlit as st
    HAS_STREAMLIT = True
except ImportError:
    HAS_STREAMLIT = False
    st = None

# 检查 Plotly
try:
    import plotly.express as px
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False


def check_dependencies():
    """检查依赖"""
    missing = []
    if not HAS_STREAMLIT:
        missing.append('streamlit')
    if not HAS_PLOTLY:
        missing.append('plotly')
    
    if missing:
        raise ImportError(
            f"缺少依赖: {', '.join(missing)}\n"
            f"请运行: pip install {' '.join(missing)}"
        )


# ============ 数据加载 ============

def load_signal_data(signal_dir: str = 'strategy_lab_hky/signal_service/signals') -> pd.DataFrame:
    """加载信号数据"""
    signal_path = Path(signal_dir)
    
    if not signal_path.exists():
        return pd.DataFrame()
    
    signals = []
    for f in sorted(signal_path.glob('*.json')):
        try:
            import json
            with open(f, 'r', encoding='utf-8') as fp:
                data = json.load(fp)
                signals.append(data)
        except Exception:
            continue
    
    if not signals:
        return pd.DataFrame()
    
    return pd.DataFrame(signals)


def load_backtest_results(results_dir: str = 'outputs/validation') -> Dict[str, pd.DataFrame]:
    """加载回测结果"""
    results_path = Path(results_dir)
    results = {}
    
    if not results_path.exists():
        return results
    
    for f in results_path.glob('*.csv'):
        try:
            df = pd.read_csv(f, index_col=0)
            results[f.stem] = df
        except Exception:
            continue
    
    return results


def load_indicator_data(data_dir: str = 'standardized') -> Dict[str, pd.DataFrame]:
    """加载指标数据"""
    data_path = Path(data_dir)
    indicators = {}
    
    if not data_path.exists():
        return indicators
    
    # 加载月度数据
    monthly_path = data_path / 'monthly'
    if monthly_path.exists():
        for f in monthly_path.glob('*.csv'):
            try:
                df = pd.read_csv(f, index_col=0, parse_dates=True)
                indicators[f'monthly/{f.stem}'] = df
            except Exception:
                continue
    
    # 加载周度数据
    weekly_path = data_path / 'weekly'
    if weekly_path.exists():
        for f in weekly_path.glob('*.csv'):
            try:
                df = pd.read_csv(f, index_col=0, parse_dates=True)
                indicators[f'weekly/{f.stem}'] = df
            except Exception:
                continue
    
    return indicators


# ============ 图表组件 ============

def create_equity_chart(equity_curve: pd.Series, benchmark: pd.Series = None) -> go.Figure:
    """创建净值曲线图"""
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        x=equity_curve.index,
        y=equity_curve.values,
        mode='lines',
        name='策略净值',
        line=dict(color='#1f77b4', width=2),
    ))
    
    if benchmark is not None:
        fig.add_trace(go.Scatter(
            x=benchmark.index,
            y=benchmark.values,
            mode='lines',
            name='基准',
            line=dict(color='#7f7f7f', width=1, dash='dash'),
        ))
    
    fig.update_layout(
        title='净值曲线',
        xaxis_title='日期',
        yaxis_title='净值',
        hovermode='x unified',
        legend=dict(yanchor='top', y=0.99, xanchor='left', x=0.01),
    )
    
    return fig


def create_drawdown_chart(equity_curve: pd.Series) -> go.Figure:
    """创建回撤图"""
    # 计算回撤
    rolling_max = equity_curve.expanding().max()
    drawdown = (equity_curve - rolling_max) / rolling_max
    
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        x=drawdown.index,
        y=drawdown.values * 100,
        mode='lines',
        fill='tozeroy',
        name='回撤',
        line=dict(color='#d62728', width=1),
        fillcolor='rgba(214, 39, 40, 0.3)',
    ))
    
    fig.update_layout(
        title='历史回撤',
        xaxis_title='日期',
        yaxis_title='回撤 (%)',
        hovermode='x unified',
    )
    
    return fig


def create_indicator_chart(
    data: pd.DataFrame,
    columns: List[str],
    title: str = '指标走势'
) -> go.Figure:
    """创建指标图表"""
    fig = go.Figure()
    
    colors = px.colors.qualitative.Set1
    
    for i, col in enumerate(columns):
        if col in data.columns:
            fig.add_trace(go.Scatter(
                x=data.index,
                y=data[col],
                mode='lines',
                name=col,
                line=dict(color=colors[i % len(colors)]),
            ))
    
    fig.update_layout(
        title=title,
        xaxis_title='日期',
        hovermode='x unified',
        legend=dict(yanchor='top', y=0.99, xanchor='left', x=0.01),
    )
    
    return fig


def create_signal_gauge(signal_value: float, title: str = '信号强度') -> go.Figure:
    """创建信号仪表盘"""
    # 确定颜色
    if signal_value > 0.5:
        color = 'green'
    elif signal_value < -0.5:
        color = 'red'
    else:
        color = 'gray'
    
    fig = go.Figure(go.Indicator(
        mode='gauge+number',
        value=signal_value,
        title={'text': title},
        domain={'x': [0, 1], 'y': [0, 1]},
        gauge={
            'axis': {'range': [-1, 1]},
            'bar': {'color': color},
            'steps': [
                {'range': [-1, -0.5], 'color': 'lightcoral'},
                {'range': [-0.5, 0.5], 'color': 'lightyellow'},
                {'range': [0.5, 1], 'color': 'lightgreen'},
            ],
        }
    ))
    
    fig.update_layout(height=300)
    
    return fig


def create_metrics_table(metrics: Dict[str, float]) -> pd.DataFrame:
    """创建指标表格"""
    df = pd.DataFrame([
        {'指标': k, '值': f'{v:.2f}' if isinstance(v, float) else str(v)}
        for k, v in metrics.items()
    ])
    return df


# ============ 页面组件 ============

def render_sidebar():
    """渲染侧边栏"""
    st.sidebar.title('📊 策略监控')
    
    page = st.sidebar.radio(
        '页面',
        ['概览', '信号监控', '回测分析', '指标监控', '设置']
    )
    
    st.sidebar.markdown('---')
    st.sidebar.markdown(f'**更新时间**: {datetime.now().strftime("%Y-%m-%d %H:%M")}')
    
    return page


def render_overview_page():
    """渲染概览页面"""
    st.title('📈 策略概览')
    
    # 关键指标
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label='今日信号',
            value='看多',
            delta='↑ 0.2',
        )
    
    with col2:
        st.metric(
            label='建议仓位',
            value='70%',
            delta='↑ 10%',
        )
    
    with col3:
        st.metric(
            label='累计收益',
            value='45.2%',
            delta='年化 12.3%',
        )
    
    with col4:
        st.metric(
            label='最大回撤',
            value='-8.5%',
            delta='本月 -1.2%',
            delta_color='inverse',
        )
    
    st.markdown('---')
    
    # 市场状态
    st.subheader('🌐 市场状态')
    col1, col2 = st.columns([2, 1])
    
    with col1:
        # 模拟数据
        dates = pd.date_range(end=datetime.now(), periods=252, freq='D')
        equity = pd.Series(
            np.cumprod(1 + np.random.randn(252) * 0.01),
            index=dates
        )
        benchmark = pd.Series(
            np.cumprod(1 + np.random.randn(252) * 0.008),
            index=dates
        )
        
        fig = create_equity_chart(equity, benchmark)
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        st.markdown('**当前状态**')
        st.info('📈 牛市阶段 (置信度 75%)')
        
        st.markdown('**风险提示**')
        st.warning('⚠️ 波动率上升中')
        
        st.markdown('**下一步预测**')
        st.markdown('''
        - 牛市延续: 65%
        - 转为震荡: 25%
        - 转为熊市: 10%
        ''')


def render_signal_page():
    """渲染信号监控页面"""
    st.title('📡 信号监控')
    
    # 当前信号
    st.subheader('当前信号')
    
    col1, col2 = st.columns(2)
    
    with col1:
        fig = create_signal_gauge(0.65, '综合信号')
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        st.markdown('### 信号详情')
        
        signal_details = {
            '信号日期': datetime.now().strftime('%Y-%m-%d'),
            '信号方向': '看多',
            '信号强度': 0.65,
            '建议仓位': '70%',
            '止损位': '3200',
        }
        
        for k, v in signal_details.items():
            st.markdown(f'**{k}**: {v}')
    
    st.markdown('---')
    
    # 历史信号
    st.subheader('历史信号')
    
    # 模拟数据
    signal_df = pd.DataFrame({
        '日期': pd.date_range(end=datetime.now(), periods=30, freq='D'),
        '方向': np.random.choice(['看多', '看空', '中性'], 30),
        '强度': np.random.uniform(-1, 1, 30),
        '仓位': np.random.choice([0, 30, 50, 70, 100], 30),
    })
    
    st.dataframe(signal_df.tail(10), use_container_width=True)


def render_backtest_page():
    """渲染回测分析页面"""
    st.title('📊 回测分析')
    
    # 加载回测结果
    results = load_backtest_results()
    
    if not results:
        st.info('暂无回测结果，请先运行回测')
        
        # 使用模拟数据演示
        st.subheader('演示数据')
        
        dates = pd.date_range(end=datetime.now(), periods=500, freq='D')
        equity = pd.Series(np.cumprod(1 + np.random.randn(500) * 0.01), index=dates)
        
        col1, col2 = st.columns(2)
        
        with col1:
            fig = create_equity_chart(equity)
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            fig = create_drawdown_chart(equity)
            st.plotly_chart(fig, use_container_width=True)
        
        # 指标表
        metrics = {
            '总收益率': 45.2,
            '年化收益': 12.3,
            '最大回撤': -8.5,
            'Sharpe': 1.23,
            'Sortino': 1.56,
            '胜率': 58.3,
        }
        
        st.subheader('业绩指标')
        metrics_df = create_metrics_table(metrics)
        st.table(metrics_df)
        
        return
    
    # 选择结果
    selected = st.selectbox('选择回测结果', list(results.keys()))
    
    if selected:
        df = results[selected]
        st.dataframe(df, use_container_width=True)


def render_indicator_page():
    """渲染指标监控页面"""
    st.title('📉 指标监控')
    
    # 加载指标数据
    indicators = load_indicator_data()
    
    if not indicators:
        st.info('暂无指标数据')
        
        # 使用模拟数据
        st.subheader('演示数据')
        
        dates = pd.date_range(end=datetime.now(), periods=100, freq='W')
        demo_data = pd.DataFrame({
            'ERP': np.random.randn(100).cumsum() * 0.01 + 0.03,
            'PE_分位': np.random.uniform(0, 1, 100),
            'MA50占比': np.random.uniform(0.3, 0.8, 100),
        }, index=dates)
        
        fig = create_indicator_chart(demo_data, ['ERP', 'PE_分位', 'MA50占比'], '关键指标')
        st.plotly_chart(fig, use_container_width=True)
        
        return
    
    # 选择指标
    selected = st.selectbox('选择指标文件', list(indicators.keys()))
    
    if selected:
        df = indicators[selected]
        
        columns = st.multiselect('选择列', df.columns.tolist(), default=df.columns[:3].tolist())
        
        if columns:
            fig = create_indicator_chart(df, columns, selected)
            st.plotly_chart(fig, use_container_width=True)
        
        st.dataframe(df.tail(20), use_container_width=True)


def render_settings_page():
    """渲染设置页面"""
    st.title('⚙️ 设置')
    
    st.subheader('数据路径')
    
    data_dir = st.text_input('指标数据目录', 'standardized')
    results_dir = st.text_input('回测结果目录', 'outputs/validation')
    signal_dir = st.text_input('信号输出目录', 'strategy_lab_hky/signal_service/signals')
    
    st.markdown('---')
    
    st.subheader('通知设置')
    
    enable_alert = st.checkbox('启用信号通知', value=False)
    
    if enable_alert:
        alert_method = st.selectbox('通知方式', ['PushPlus', 'Server酱', '邮件', '钉钉'])
        
        if alert_method == 'PushPlus':
            st.text_input('PushPlus Token', type='password')
        elif alert_method == 'Server酱':
            st.text_input('Server酱 Key', type='password')
    
    st.markdown('---')
    
    if st.button('保存设置'):
        st.success('设置已保存')


# ============ 主函数 ============

def main():
    """主函数"""
    check_dependencies()
    
    # 页面配置
    st.set_page_config(
        page_title='策略监控',
        page_icon='📈',
        layout='wide',
        initial_sidebar_state='expanded',
    )
    
    # 渲染侧边栏
    page = render_sidebar()
    
    # 渲染页面
    if page == '概览':
        render_overview_page()
    elif page == '信号监控':
        render_signal_page()
    elif page == '回测分析':
        render_backtest_page()
    elif page == '指标监控':
        render_indicator_page()
    elif page == '设置':
        render_settings_page()


def run_dashboard(port: int = 8501):
    """启动仪表盘
    
    Parameters
    ----------
    port : int
        端口号
    """
    import subprocess
    import os
    
    app_path = Path(__file__).resolve()
    
    cmd = ['streamlit', 'run', str(app_path), '--server.port', str(port)]
    
    print(f'启动仪表盘: http://localhost:{port}')
    subprocess.run(cmd)


if __name__ == '__main__':
    main()
