# 全指标回测汇总报告

生成时间: 2025-11-25 16:30:56

## 1. 基础回测结果

### 按Sharpe排序

| indicator            | index     | signal_type   |   total_return_pct |   annual_return_pct |   sharpe_ratio |   max_drawdown_pct |   total_trades |
|:---------------------|:----------|:--------------|-------------------:|--------------------:|---------------:|-------------------:|---------------:|
| Boll_Upper_CYB       | 399006.SZ | contrarian    |            131.826 |               5.835 |          0.163 |             18.625 |              0 |
| Boll_Upper_ZZ500     | 000905.SH | contrarian    |            108.138 |               4.129 |          0.114 |             24.107 |              0 |
| Boll_Lower_CYB       | 399006.SZ | contrarian    |            210.017 |               7.931 |          0.109 |             59.606 |              0 |
| Boll_Lower_ZZ500     | 000905.SH | contrarian    |            197.861 |               6.209 |          0.093 |             60.619 |              0 |
| ERP_CYB              | 399006.SZ | momentum      |             46.511 |               4.529 |          0.076 |             44.084 |              0 |
| Boll_Upper_HS300     | 000300.SH | contrarian    |             61.074 |               2.666 |          0.066 |             21.347 |              0 |
| Boll_Lower_HS300     | 000300.SH | contrarian    |             89.763 |               3.599 |          0.063 |             58.732 |              0 |
| NewHighLow_Ratio     | 000300.SH | momentum      |             60.122 |               2.944 |          0.061 |             28.989 |              0 |
| IF_MemberPos_Ratio   | 000300.SH | momentum      |             32.144 |               2.927 |          0.060 |             23.787 |              0 |
| NewHighLow_Diff      | 000300.SH | momentum      |             58.113 |               2.857 |          0.058 |             32.334 |              0 |
| MarginTurnover_Ratio | 000300.SH | contrarian    |             45.896 |               2.574 |          0.051 |             32.017 |              0 |
| ERP_HS300            | 000300.SH | momentum      |             23.020 |               2.432 |          0.050 |             25.372 |              0 |
| Margin_Ratio         | 000300.SH | contrarian    |             38.252 |               2.341 |          0.045 |             33.762 |              0 |
| IF_MemberPos_NetLong | 000300.SH | momentum      |             23.578 |               2.215 |          0.044 |             25.130 |              0 |
| MA120_Distance_ZZ500 | 000905.SH | contrarian    |             47.202 |               2.268 |          0.044 |             45.825 |              0 |
| PCR_OI_Monthly       | 000300.SH | contrarian    |             16.865 |               1.518 |          0.029 |             36.567 |              0 |
| ERP_ZZ500            | 000905.SH | momentum      |              9.489 |               1.057 |          0.019 |             35.341 |              0 |
| IM_Basis             | 000852.SH | momentum      |              3.165 |               1.047 |          0.017 |             25.068 |              0 |
| IF_Basis             | 000300.SH | momentum      |             13.365 |               0.850 |          0.011 |             30.149 |              0 |
| PCR_OI_Weekly        | 000300.SH | contrarian    |              8.142 |               0.772 |          0.010 |             30.150 |              0 |
| MoneyFlow_Weekly     | 000300.SH | momentum      |              8.341 |               0.533 |          0.005 |             38.423 |              0 |
| IF_MemberPos_NetChg  | 000300.SH | momentum      |              7.601 |               0.761 |          0.005 |             23.396 |              0 |
| MA120_Distance_HS300 | 000300.SH | contrarian    |              0.046 |               0.003 |         -0.002 |             43.433 |              0 |
| MA60_Ratio           | 000300.SH | contrarian    |             -6.605 |              -0.396 |         -0.008 |             49.420 |              0 |
| MA50_Ratio           | 000300.SH | contrarian    |            -16.241 |              -1.023 |         -0.021 |             50.822 |              0 |
| LimitUpDown_Ratio    | 000300.SH | contrarian    |            -13.198 |              -0.818 |         -0.023 |             44.500 |              0 |
| MA90_Ratio           | 000300.SH | contrarian    |            -18.166 |              -1.156 |         -0.023 |             48.651 |              0 |
| PCR_Turnover_Weekly  | 000300.SH | contrarian    |            -18.392 |              -1.976 |         -0.052 |             39.804 |              0 |
| IC_Basis             | 000905.SH | momentum      |            -18.300 |              -1.998 |         -0.062 |             38.776 |              0 |

### Top 5 指标 (按Sharpe)

- **Boll_Upper_CYB**: Sharpe=0.163, Return=131.83%, MaxDD=18.62%
- **Boll_Upper_ZZ500**: Sharpe=0.114, Return=108.14%, MaxDD=24.11%
- **Boll_Lower_CYB**: Sharpe=0.109, Return=210.02%, MaxDD=59.61%
- **Boll_Lower_ZZ500**: Sharpe=0.093, Return=197.86%, MaxDD=60.62%
- **ERP_CYB**: Sharpe=0.076, Return=46.51%, MaxDD=44.08%

## 2. 稳健性测试结果

### 2.1 样本内外对比

| indicator            |   ('sharpe_ratio', 'in_sample') |   ('sharpe_ratio', 'out_of_sample') |   ('total_return_pct', 'in_sample') |   ('total_return_pct', 'out_of_sample') |
|:---------------------|--------------------------------:|------------------------------------:|------------------------------------:|----------------------------------------:|
| Boll_Lower_CYB       |                           0.104 |                               0.116 |                              93.172 |                                  58.431 |
| Boll_Lower_HS300     |                           0.082 |                              -0.002 |                              87.733 |                                   0.521 |
| Boll_Lower_ZZ500     |                           0.100 |                               0.074 |                             135.144 |                                  24.763 |
| Boll_Upper_CYB       |                           0.160 |                               0.165 |                              69.404 |                                  35.954 |
| Boll_Upper_HS300     |                           0.089 |                              -0.025 |                              55.911 |                                   2.917 |
| Boll_Upper_ZZ500     |                           0.127 |                               0.068 |                              82.179 |                                  13.014 |
| ERP_CYB              |                          -0.014 |                               0.110 |                              -2.356 |                                  48.822 |
| ERP_HS300            |                           0.036 |                               0.050 |                               5.454 |                                  15.154 |
| ERP_ZZ500            |                          -0.104 |                               0.081 |                             -13.339 |                                  25.721 |
| IC_Basis             |                          -0.222 |                               0.053 |                             -29.697 |                                  15.223 |
| IF_Basis             |                          -0.001 |                               0.031 |                               2.972 |                                   9.793 |
| IF_MemberPos_NetChg  |                           0.007 |                               0.002 |                               3.475 |                                   3.645 |
| IF_MemberPos_NetLong |                           0.033 |                               0.057 |                               8.349 |                                  14.025 |
| IF_MemberPos_Ratio   |                           0.062 |                               0.057 |                              15.067 |                                  14.669 |
| IM_Basis             |                         nan     |                               0.017 |                             nan     |                                   3.165 |
| LimitUpDown_Ratio    |                          -0.028 |                              -0.011 |                             -14.154 |                                   0.620 |
| MA120_Distance_HS300 |                           0.002 |                              -0.017 |                              -0.210 |                                  -0.063 |
| MA120_Distance_ZZ500 |                           0.040 |                               0.053 |                              26.308 |                                  14.767 |
| MA50_Ratio           |                          -0.021 |                              -0.024 |                             -14.518 |                                  -2.639 |
| MA60_Ratio           |                          -0.016 |                               0.010 |                             -11.195 |                                   4.536 |
| MA90_Ratio           |                          -0.030 |                              -0.008 |                             -18.345 |                                  -0.325 |
| MarginTurnover_Ratio |                           0.070 |                               0.010 |                              38.450 |                                   4.914 |
| Margin_Ratio         |                           0.028 |                               0.086 |                              12.029 |                                  22.222 |
| MoneyFlow_Weekly     |                           0.020 |                              -0.022 |                              10.856 |                                  -2.438 |
| NewHighLow_Diff      |                           0.100 |                              -0.049 |                              68.391 |                                  -6.410 |
| NewHighLow_Ratio     |                           0.094 |                              -0.029 |                              62.050 |                                  -1.536 |
| PCR_OI_Monthly       |                           0.006 |                               0.049 |                               1.223 |                                  14.001 |
| PCR_OI_Weekly        |                          -0.020 |                               0.034 |                              -2.566 |                                  10.603 |
| PCR_Turnover_Weekly  |                          -0.043 |                              -0.062 |                              -8.389 |                                 -11.390 |

### 2.2 成本敏感性

| indicator            |   0.0005 |   0.001 |   0.002 |   0.003 |
|:---------------------|---------:|--------:|--------:|--------:|
| Boll_Lower_CYB       |   213.24 |  210.02 |  203.23 |  196.52 |
| Boll_Lower_HS300     |    92.02 |   89.76 |   85.54 |   81.11 |
| Boll_Lower_ZZ500     |   201.99 |  197.86 |  190.16 |  182.53 |
| Boll_Upper_CYB       |   134.18 |  131.83 |  127.29 |  122.64 |
| Boll_Upper_HS300     |    63.12 |   61.07 |   56.59 |   52.00 |
| Boll_Upper_ZZ500     |   111.37 |  108.14 |  103.49 |   99.29 |
| ERP_CYB              |    47.61 |   46.51 |   44.49 |   42.45 |
| ERP_HS300            |    23.78 |   23.02 |   21.33 |   19.75 |
| ERP_ZZ500            |    10.23 |    9.49 |    7.87 |    6.47 |
| IC_Basis             |   -15.16 |  -18.30 |  -24.22 |  -29.66 |
| IF_Basis             |    19.59 |   13.36 |    1.82 |   -8.48 |
| IF_MemberPos_NetChg  |    13.06 |    7.60 |   -2.66 |  -11.90 |
| IF_MemberPos_NetLong |    27.25 |   23.58 |   16.40 |    9.65 |
| IF_MemberPos_Ratio   |    36.59 |   32.14 |   23.72 |   15.92 |
| IM_Basis             |     4.47 |    3.17 |    1.05 |   -1.34 |
| LimitUpDown_Ratio    |    -7.91 |  -13.20 |  -22.99 |  -31.40 |
| MA120_Distance_HS300 |     3.59 |    0.05 |   -6.72 |  -13.08 |
| MA120_Distance_ZZ500 |    52.63 |   47.20 |   37.89 |   28.43 |
| MA50_Ratio           |   -13.27 |  -16.24 |  -22.06 |  -27.64 |
| MA60_Ratio           |    -3.13 |   -6.61 |  -12.99 |  -18.89 |
| MA90_Ratio           |   -15.20 |  -18.17 |  -23.71 |  -28.74 |
| MarginTurnover_Ratio |    52.02 |   45.90 |   34.55 |   23.92 |
| Margin_Ratio         |    39.11 |   38.25 |   36.42 |   34.75 |
| MoneyFlow_Weekly     |    17.45 |    8.34 |   -7.58 |  -21.21 |
| NewHighLow_Diff      |    66.53 |   58.11 |   42.36 |   28.18 |
| NewHighLow_Ratio     |    67.14 |   60.12 |   47.22 |   35.05 |
| PCR_OI_Monthly       |    18.60 |   16.86 |   13.51 |   10.35 |
| PCR_OI_Weekly        |    11.59 |    8.14 |    0.96 |   -5.65 |
| PCR_Turnover_Weekly  |   -15.03 |  -18.39 |  -24.53 |  -30.22 |

## 3. 结论与建议

基于回测结果，以下指标表现较好，建议优先考虑：

