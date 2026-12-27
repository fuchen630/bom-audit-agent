# examples — 演示工程与样例数据

用于演示和复现的最小 `.esch2` 工程文件（纯文本，不含密钥，可直接入库）：

| 文件 | 说明 | 预期结果 |
|---|---|---|
| `demo_ok.esch2` | 正常工程：U1=NE555(C504549)、C1=100nF(C14663)，料号封装齐全 | 0 风险，可直接下单 |
| `demo_missing.esch2` | 异常工程：U1 缺立创编号、C1 缺封装 | 检出 2 项风险并给出修复建议 |

复现命令：

```bash
python src/chat.py examples/demo_ok.esch2 --goal "这块板能不能直接下单？"
python src/chat.py examples/demo_missing.esch2 --goal "有哪些风险？怎么修？"
python src/main.py examples/demo_missing.esch2 --md 报告.md --csv 清单.csv
```

配套演示视频分镜脚本见 `docs/演示视频分镜脚本.md`。
