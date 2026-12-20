# Padding in the T013 GPU embedding, measured on CPU (2026-12-20)

The same titled units, the same Qwen tokenizer settings (272-token cap, each batch padded to its longest unit), corpus order, batch 64 as on the L4 (`GPU_BATCH`). Script: `padding.py` beside this file.

| Domain | Units | Median length | Real tokens | Token positions computed | Padding share | Sorted by length |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BeIR/nq | 202,789 | 97 | 22.2M | 54.6M | 59.3% | 0.0% |
| ERB 10M | 46,747 | 234 | 9.9M | 12.7M | 21.8% | 0.1% |

Positions computed per GPU second: NQ 54.6M / 5,192 s = 10.5K; ERB 10M 12.7M / 1,206 s = 10.5K. The L4 computed positions at the same rate in both domains, so padding explains the whole cost gap. Batch size and short passages matter only through the padding they cause.

At the same rate without padding, NQ would take about 22.2M / 10.5K ≈ 2,100 s, about $0.022 per 1M counted tokens at $0.736/h. That is an estimate. RFC-0007's fresh L4 run is the measurement.

The cost denominator (20.0M) is counted with the RFC-0002 encoder's tokenizer on the units without the Qwen instruction. The Qwen tokens actually encoded are 22.2M for NQ (titles included; 2.6% of units hit the cap) and 9.9M for ERB 10M (6.9% hit the cap).
