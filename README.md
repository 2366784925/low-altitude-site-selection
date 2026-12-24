# 深圳物流配送无人机场站选址评估原型（Python 最小可运行版）

## 在线预览

- **适宜性地图 Demo（可交互）**：https://2366784925.github.io/low-altitude-site-selection/outputs/site_map.html
- **站点入口**：https://2366784925.github.io/low-altitude-site-selection/

> 说明：仓库主页仅展示源码与文档；点位、分级配色与需求热力的可交互地图部署在 GitHub Pages 上，点上方 Demo 链接即可查看。

## 1. 项目概述
面向规划从业者和低空物流基础设施前期选址，将政策规则、空间数据与自然语言需求整合为可追溯的场站评估流程：
自然语言输入 → 参数解析 → 规则核验 → 硬约束否决 → 软因子加权评分 → 约束自检 → 场站解释卡与报告生成。

当前为最小原型：公开规划枢纽按附属建筑物地址经高德地理编码/POI 检索校对坐标，属于场所级点位；末端配送机巢精确落点未公开。软因子由周边 1 公里 POI 代理指标计算，档位边界为经验分段；敏感距离、用地现状与真实需求热力尚未接入，不构成深圳全域真实选址结论。

## 2. 目录结构
```
low-altitude-site-selection/
├── data/
│   ├── policies_real.json        # 15 份政策/资料元数据、条款摘录、效力状态、来源链接
│   ├── policy_rules_real.json    # 21 条规则候选（规则引擎主输入，含场景标签）
│   ├── hubs_public.csv           # 13 个近期规划枢纽清单（含是否物流相关）
│   ├── candidates.csv             # 核验池候选（10 枢纽 + 40 POI 地块 + 3 示例，由脚本生成）
│   ├── demand_grid.csv           # 24 个示例需求网格
│   ├── policies_sample.json / rules.csv / rule_review.csv  # 早期演示数据，主流程未读取
├── src/
│   ├── config.py                 # 路径、默认权重、分级阈值、字段映射、场景标签、5 组敏感性权重
│   ├── amap_client.py             # 高德地理编码与 POI 检索（标准库，无第三方依赖）
│   ├── build_candidates.py        # 读枢纽清单、反查坐标、生成 candidates.csv
│   ├── engine.py                 # 规则加载、归一化、比较、硬规则判定、评分与分级
│   ├── blind_spots.py            # Haversine 距离、盲区识别与聚类
│   ├── sensitivity.py             # 多组权重下的排名、标准差与 Top3 统计
│   ├── agent.py                  # 意图解析、阈值覆盖、链路自检、结果汇总
│   ├── score_factors.py           # 周边 1 公里 POI 代理指标打分与经验分段
│   ├── llm_client.py              # 对话模型调用入口（OpenAI 兼容，缺配置降级）
│   ├── extract_rules.py           # 政策条款 → LLM 抽取候选规则（含重试）
│   ├── audit_extract.py           # 候选规则与人工基准核对、覆盖率统计
│   ├── build_review.py            # 55 条候选逐条复核判定（采纳/待补/驳回）落表
│   ├── draft_rules.py             # 候选条目结构化：补字段/operator/阈值/定级，并落逐条复核判定
│   ├── build_map.py              # 由评估结果生成单文件适宜性地图 HTML
│   ├── report.py                  # 规则分组、报告、解释卡、PRD、CSV/JSON 导出
│   └── main.py                   # 主流程入口
├── .env.example                  # 高德 Key 与城市配置模板
└── outputs/
    ├── evaluation_report.md      # 评估报告（规则分组、否决溯源、盲区、敏感性、自检）
    ├── one_page_prd.md           # 一页 PRD
    ├── evaluation_result.json     # 完整评估结果
    ├── candidate_results.csv      # 候选场站结果表（评分链路）
    ├── candidate_pool.csv         # 完整候选池名单+经纬度（10 枢纽 + 40 POI 地块，不打分）
    ├── poi_candidates.csv         # POI 推断候选地块名单（非已建场站）
    ├── rules_real.csv             # 规则候选表导出
    ├── extracted_rules.json       # LLM 抽取候选规则（按条款归集，含状态）
    ├── extract_audit.md/.json     # 抽取核对摘要、覆盖率与逐条复核结论
    ├── review_rules.csv           # 55 条候选逐条复核表（采纳/待补字段/驳回 + 补齐状态）
    ├── drafted_rules.json         # 已结构化候选规则（adopted/reviewed_pass/reviewed_adjust/drafted 分级）
    ├── site_map.html              # 单文件适宜性地图（Leaflet，本地资产）
    └── cards/                     # 通过场站解释卡
```

## 3. 运行方式
环境：Windows + Python 3.13，仅使用标准库；高德 Web 服务 Key 放在 `.env`（参考 `.env.example`）。

```powershell
# 1. 按公开枢纽地址反查坐标，生成 candidates.csv
python src/build_candidates.py
# 2. 周边 POI 代理因子打分（build 会重置因子占位，必须接在其后）
python src/score_factors.py all
# 3. 跑评估主流程
python src/main.py
# 可选：传入自然语言查询
python src/main.py "配送服务半径3公里，避开学校医院200米，优先选择配送需求集中、道路可达的物流场站"

# 可选：LLM 规则抽取、逐条复核、结构化与人工基准核对（依赖 .env 中 LLM 配置）
python src/extract_rules.py
python src/build_review.py
python src/draft_rules.py
python src/audit_extract.py

# 可选：生成适宜性地图 HTML（数据来自 evaluation_result.json）
python src/build_map.py
```

运行结果写入 `outputs/`，控制台输出评估耗时、通过/否决场站数与盲区簇数量。

## 4. 规则分组口径
| 分组 | 判定依据 | 说明 |
| --- | --- | --- |
| 政策依据 | 有官方来源链接，且证据类型非学术研究参考 | 保留条款、原文摘录、适用范围与来源链接 |
| 项目参数 | 证据类型为 `project_setting` | 演示或内控阈值，不能等同政策强制条款；学校/医院 200 米缓冲即属此类 |
| 待人工复核 | 缺空间字段、需噪声/净空/空域评估、研究参考参数、派生政策规则或需主管部门确认 | 接入真实数据并完成复核后，再转为最终硬约束 |
| 非本次场景 | 医疗配送、政务飞行等规则 | 不纳入本次物流配送核验，单独列出备查 |

证据分级关键结论：
- 公开检索未发现深圳统一规定“学校、医院一律 200 米”的强制条款，200 米只能标注为项目内控缓冲参数。
- 3 公里服务半径主要对应消费类即时配送商圈网络；医疗配送 3 公里是覆盖优先级，政务飞行为 2 公里，不可一刀切。
- 团体标准中的 300 米/500 米仅针对军事、核设施、危险品、电厂、变电站、加油气站、重要行政机构等列举设施，不适用于学校医院。
- 征求意见稿、团体标准、学术论文参数与现行有效政策分开标注，避免把非强制或研究参数写成政策条款。

## 5. 当前原型结果
- 候选池名单（`candidate_pool.csv`）：10 个公开规划枢纽 + 40 个高德 POI 推断候选地块（物流园/配送中心/快递转运/仓储），列名称、片区、地址与经纬度；POI 地块标注为"推断候选地块，非已建场站"。
- 评分链路：核验池共 53 条，通过 50 条（10 枢纽 + 40 POI 地块），否决演示点 3 个；识别服务盲区簇基于示例需求网格。解释卡仅对 10 个公开枢纽出具，POI 地块留在结果表与报告中。
- 否决演示溯源：S01 学校距离不足、S03 居住用地不在兼容白名单、S02 命中生态敏感区；示例点仅用于跑通硬否决与评分链路。
- 软因子权重：配送需求 0.35、道路可达 0.25、用地兼容 0.20、重复布设 0.20；分级 A≥80、B≥65、C≥50、D<50。软因子口径：需求分=用地基础档+周边餐饮/住宅密度微调，活动热度按用地性质映射（均为代理估计，非真实订单或实测人流）；可达性暂以公交站数与最近距离代理，待接高德矢量路网；用地按类型兼容计分；竞争按周边同类物流点反向计分。经验分段待真实空间数据替换后重新校准。
- 自检 6 项全部通过：权重和为 1、政策依据有来源链接、项目参数单独标注、否决项记录失败项、评分位于 0—100 区间、公开枢纽坐标来源可追溯。

## 6. 已知边界与后续操作

### 本轮已完成（LLM 规则抽取链路）
1. 人工整理 21 条基准规则：从 15 份真实政策文件逐条摘录、结构化，附条款号、原文与官方链接。
2. LLM 抽取：36 条款经对话模型处理，抽出 55 条候选规则（ok 33 / parse_fail 3 / error 0）。
3. 覆盖率核对：政策类基准 20 条粗对齐覆盖 19 条（覆盖率 0.95），未覆盖 1 条为用地兼容白名单。
4. 逐条复核与结构化：55 条候选复核判定为采纳成型 3、复核通过 33、字段对齐调整 4、驳回 15；原待补字段全部补齐，待办 0。

### 后续待做（按优先级）
1. **接入真实空间数据**：深圳真实 POI、订单/人口热力、路网里程、用地现状、生态红线、机场净空、管制空域、噪声敏感点图层，替换当前软因子代理得分与敏感距离（对应 #19、#20）。
2. **规则转硬约束**：对复核通过但仍缺空间字段的条目，接入真实图层或取得主管部门/专家确认后，再决定是否转为最终硬约束；外部参考、研究参数与非本次场景条目不进硬约束引擎。
3. **字段级核对（可选，本轮未做）**：扩大基准样本后开展字段名、阈值与定级的一致性校验；本轮未做大样本实测，95% 仅为关键词粗对齐的类型覆盖率。
4. **盲区数据替换**：服务盲区当前基于 24 个示例需求网格，待真实需求热力接入后重新测算。

### LLM 规则抽取口径与边界
- 已接入对话模型（`.env` 配置 `LLM_BASE_URL` / `LLM_MODEL` / `LLM_API_KEY`）。
- 覆盖率为关键词粗对齐，非字段级严格一致率；基准本身也是人工整理，不等于官方标准答案；样本有限，本轮未做大样本实测。
- `parse_fail` 多为责任主体、用地分类目录、发展导向等不构成选址约束的条款，未纳入候选规则。

## 7. 规则结构化字段规范

人工基准与 AI 草稿使用同一套字段格式，以便逐字段比对；格式一致是为了比对，内容可信度由人工复核保证。

| 字段 | 含义 | 取值说明 |
| --- | --- | --- |
| `target_field` | 要检查的数据字段 | 机器判断对象，如 `near_high_voltage_corridor` |
| `operator` | 判断方式 | `eq` 等于 / `lte` 小于等于 / `gte` 大于等于 / `in` 属于列举 / `required` 必须具备 / `assessment_required` 需专项评估 |
| `threshold` | 阈值 | 有数值填数值；纯原则留空 `null`，不得自编距离 |
| `unit` | 单位 | `m` / `㎡` / `boolean` / `assessment` / `standard` / `land_use_category` |
| `severity` | 定级 | `hard_candidate`、`hard_candidate_for_passenger_cargo`、`soft_candidate`、`soft_candidate_or_scenario_hard`、`soft_reference_or_project_parameter`、`project_parameter_only` |
| `evidence_type` | 证据类型 | `explicit_principle`、`explicit_threshold`、`derived_from_policy`、`explicit_standard_reference`、`explicit_threshold_with_scope`、`research_reference`、`project_setting` |
| `scenario` | 适用场景 | `general` / `logistics` / `medical` / `government` |
| `evidence_text` / `source_url` | 原文摘录与出处链接 | 溯源留底 |

**两种常见写法**
- 有明确数字：填运算符 + 阈值 + 单位（如消费配送半径 `lte 3000 m`）。
- 只有原则、无数字：阈值留空，标 `assessment_required` / `required`，待现场或图层评估。

**复核状态分级**
- `adopted`：采纳成型，字段齐全。
- `reviewed_pass`：复核通过，字段/阈值/定级与基准或原文一致。
- `reviewed_adjust`：字段名对齐基准后修正。
- `drafted`：已结构化，待复核（本轮已清零）。
- `todo`：字段未补齐的临时状态（本轮已清零）。
