# 镖体气动仿真 — 面向强化学习控制的气动数据集与全链路 CFD

**一句话**: 给真实飞镖镖体 (南航镖复刻构型, X 布局四板翼 + 四片尾缘舵) 建一条
CAD → 网格 → 求解 → 气动表的全链路 CFD 产线, 产出强化学习飞控**直接可查**的
定常气动数据集 —— 状态 (V, α, β, δ) → 六分量力/力矩, 运动积分归 MuJoCo。

**2026-12-15**: ①仓库重构——镖体仿真主线集中于 `dart/` 与 `openfoam/airframe-sweep` +
`wt_jobs`（产线脚本物理路径未动）；实物风洞遗产线整体收入 `legacy-windtunnel/`。
②高攻角 CY 左右不对称破案（evt_168，v2 定案=大攻角涡不对称确定性锁定），
见 [docs/HIGH_ALPHA_AUDIT_1215.md](docs/HIGH_ALPHA_AUDIT_1215.md)。

新读者按身份走:
- **视觉/算法侧 (RL/制导)** → 读 [§ 交付现状](#交付现状-2026-12-15) +
  [docs/dataset_delivery.md](docs/dataset_delivery.md) §0 (五分钟接入);
- **CFD/产线侧** → 读 [§ 全链路管线](#全链路管线) + [AUTOPILOT.md](AUTOPILOT.md) (无人值守规程);
- 想了解风洞实物 → 跳 [§ 风洞技术栈 (ver1.0 遗产)](#风洞技术栈-ver10-遗产)。

```
WindTunnelSuite/
├── README.md / AUTOPILOT.md   顶层文档 (镖体主线总览 / 无人值守手册)
├── dart/                ★ 镖体仿真代码主线
│   ├── aero/              气动查表 (主表 aero_table.csv + lookup_aero + delta/damp)
│   ├── sim_core/          Phase 0 占位仿真器 (MuJoCo 接棒在议)
│   ├── guidance/          PN/PID 制导律
│   ├── detector/ eval/    目标检测 / 蒙特卡洛评估
│   ├── models/            glider URDF
│   └── scripts/           自测脚本 (venv 重建法见 dart/README.md)
├── openfoam/airframe-sweep/   ★ 镖体 CFD 产线本体 (make_case/run_sweep/pack 审计/post_process + cad/ 几何真源)
├── wt_jobs/             ★ 扫气任务队列 / 四机 fleet_ops / collect 合并 / 工具 lib / 仪表台 www
├── legacy-windtunnel/   [遗产] 实物风洞技术栈
│   ├── WindTunnel3D/      桌面风洞 GPU LBM (FluidX3D)
│   ├── FanSim3D/          离心风机 GPU LBM
│   ├── openfoam/          windtunnel-base / windtunnel-mrf 风洞 case
│   └── renders/           渲染成果图
├── docs/                文档 (现行 + legacy-windtunnel/ 遗产线)
├── wt/                  数据分层工具 (NAS vault, docs/data-vault.md)
├── devlog/              全程决策与踩坑日志 (审计链)
└── memory/              域事件流 (wt 域, 全程可回放)
```

> 仓库可整体挪到任何盘符任何路径直接使用 (无盘符硬编码, 相对推导 + 环境变量覆盖)。
> `openfoam/airframe-sweep` 与 `wt_jobs` 物理路径保持不动：产线脚本 (run_pack.sh /
> fleet_ops / schtasks 任务) 引用面大，2026-12-15 重构刻意不挪这两个；若将来要挪，
> 先 `grep -rn "airframe-sweep" --include="*.sh" --include="*.py"` 全量清点引用。

## 交付现状 (2026-12-15)

| 件 | 路径 | 状态 |
|---|---|---|
| **气动主表** | `wt_jobs/collect/master_final.csv` — **935 工况** = V10-20 十一档 × α±30 十七档 (失速带 2.5° 加密) × β±5 五档 (δ=0), 2026-12-07 四机审计 1013 例全 VALID 收官 ([ACCEPTANCE_1207.md](docs/ACCEPTANCE_1207.md)) | ✅ |
| **查表实现** | `dart/aero/lookup_aero.py` — 纯 numpy 引擎无关, 三线性插值, 出域钳位+RuntimeWarning, 表更新热加载; **已换读 master_final 935 行** (旧 546 归档 `dart/aero/aero_table_t0_546_legacy.csv`) | ✅ 7/7 自测 |
| **舵效 δ 表** | `dart/aero/delta_table_v5.csv` — ±10° 单锚 10 位形 (SURF5 主线口径 12-08 重算, 残差收敛 10~100×) + `delta_lookup.py` | ✅ 6/6 |
| **动导数 damp** | `dart/aero/damp_defaults.json` — ⚠️ 数值作废暂留 (VOID_SOURCE 警示), RL 短期用 RANS 部件法 Cmq≈−0.23~−0.30, M3 前实飞标定 (evt_160) | ⚠️ |
| **几何真源** | `openfoam/airframe-sweep/cad/v1/cfd_geom_multi_parallel/` — B 系平行基准 (v4 真铰链轴); 30 件全水密, 无外露单侧特征 (12-15 目检) | ✅ |
| **新镖体** | `openfoam/airframe-sweep/cad/v2_newdarts/` — 三角翼 + 铝龙骨 v2 (STEP, 12-11/12-15 解析入库) | 🔍 解析完毕待 CFD |
| **交付文档** | [docs/dataset_delivery.md](docs/dataset_delivery.md) — 口径/限制/责任真源 (§0 交接指南 v1.0: 五分钟接入实测全过) | ✅ |

**高攻角数据使用注记 (12-15 evt_168 v2 定案)**: |α|≥15° 的 CY/Cn 通道存在**偶性偏置
(左右不对称, 中位 0.036/max 0.1095)**。根因=**大攻角头部涡不对称的确定性锁定**（X 布局弹体经典现象；
非数值分岔——两代表同号同值复现到 4%；非外露几何不对称——CAD 单侧套筒经目检+水密性验证
完全藏在壳体内不参与气动）。RL 消费：|α|≤12.5° 全通道准入；深失速带 CY/Cn 偶分量当
确定性行为消费（表内自洽），侧向控制律按 **±0.11 包络**鲁棒化（p95=0.076/max=0.1095）；CY 奇分量（β 响应主干）与
CD/Cm/CL 主干正常可信。逐条违例清单 `wt_jobs/violations_full.csv`，完整证据链与
扩表准入门槛见 [docs/HIGH_ALPHA_AUDIT_1215.md](docs/HIGH_ALPHA_AUDIT_1215.md)。

五分钟接入: `sys.path` 指到 `dart/aero` 后
`lookup_aero(V, alpha, beta, de, da, dr) → (F_B, M_B)` —— 完整 Quickstart 见
[dataset_delivery.md §0.2](docs/dataset_delivery.md)。

## 核心气动结论 (RL 增稳设计的定量输入)

| 结论 | 实测铁证 (935 全表复核, evt_160) | 含义 |
|---|---|---|
| **双轴强静不稳定** | Cm_α = **+0.52/rad** (5~10° 段 0.48~0.49 无拐折); Cn_β = **−0.64/rad** | 弹体天然发散, **增稳是 RL/制导的硬责任, 纯 PN 外环必发散** |
| 升力线性 | CL_α = +2.39/rad | 可信域内插值安全 (深失速带 CY 见上注记) |
| 大攻角涡不对称 | \|α\|≥15° CY/Cn 偶偏置中位 0.036/max 0.1095, β=0 总体独大, 确定性锁定 | 侧向控制律按 ±0.11 包络鲁棒化; 见 HIGH_ALPHA_AUDIT §3b |
| 分岔区 | α±5 × β±2.5-5 七组 CD 双簇 | 照旧打标降权 |
| damp 口径 | RANS 部件法 Cmq≈−0.23~−0.30 (低角速度影响小 / 高角速度+舵机频繁换向显著放大) | 防 RL 高频抖舵; 与 Cn_β 强静不稳耦合=短周期振荡危险区 |

已知边界 (诚实清单): GPU 线 LBM 数据 11-10 起全部作废 (体素化抹除 evt_137 + 力链缺陷,
修复后引擎 t8 参考解在档不可替换交付数字) / com·惯量 PLACEHOLDER (实机称重前力矩绝对精度
以此为上限, recompute_cm 链路就绪) / X 布局四舵独立角与 + 布局混控约定不混用
—— 全部七条见 [dataset_delivery §0.4](docs/dataset_delivery.md)。

## 全链路管线

三代版本谱系 (实物风洞 → 全链路架构 → 纯数据集) 总览:
[docs/aeroacoustic_project_versions.md](docs/aeroacoustic_project_versions.md)。

```
CAD (STEP 30 实体) ──解析──> 镖体装配 (B 系, 114.6×239.3mm, X 布局四板翼+四舵 δ1..δ4)
   │                              │
   ├─ deflect_stl.py (v4 真铰链轴) ──> δ-位形几何 (Rodrigues 自检 ±10.0000°)
   │
   └─==> OpenFOAM v12 (CPU, qianli 链式/四机任务包) — snappyHexMesh SURF5/FIN7/BOX3, simpleFoam k-ω SST
           make_case → run_pack (分片/审计/守卫) → post_process(风轴系数) → collect 合并 → verify 六道关
```

- **生产纪律**: 四机任务包协议 (qianli/NUC1/NUC2/桌面, 分片+审计+守卫合并)
  见 [docs/task_pack_protocol.md](docs/task_pack_protocol.md); 断电三防 (哨兵拉回 +
  recover 回填 + chain 补跑); 表 append-only。产线 2026-12-08 全线下电 (等新镖体),
  **重启前先把本重构 (dart/ 与 legacy-windtunnel/) 同步给四机**——四机老克隆里仍有
  `guidance_sim` 旧路径假设 (sync_and_audit / run_sweep 的 OUT_CSV 默认值已在本仓修正)。
- **数据分层**: 大体积运行数据 (vtk 快照等) 跑完即归档 NAS vault, 本地只留运算端 ——
  `bash wt/wt.sh push/pull`, 手册 [docs/data-vault.md](docs/data-vault.md)。
- **对接文档链**: [guidance_loop_dev_spec.md](docs/guidance_loop_dev_spec.md) (接口/坐标系/验收) →
  [control_approach_roadmap.md](docs/control_approach_roadmap.md) (经典 PN 基线 → A=DAgger / B=残差 RL) →
  [dart/README.md](dart/README.md) (闭环代码) →
  [openfoam/airframe-sweep/README.md](openfoam/airframe-sweep/README.md) (扫气工作区)。
- 算力排期: [compute_schedule_1108.md](docs/compute_schedule_1108.md); 架构审查:
  [architecture_review_1103.md](docs/architecture_review_1103.md)。

## 交接与升级路径

| 里程碑 | 内容 | 状态 |
|---|---|---|
| 实机称重 → recompute_cm | 曼波提供质量/com/惯量 → `openfoam/airframe-sweep/recompute_cm.py` 零重跑重出全表力矩 | 链路就绪待数值 |
| 新镖体三件 CAD 目检 | 铝龙骨 gouz 空几何 / 三角翼 7 极值角点 / 双镖销轴方向 (evt_163-165) | **待曼波** |
| 验网格源小批（试验 A） | V15 α±27.5 β0 四例网格 y 平移裁决 (evt_171): 双因素=方向几何锁定+幅度网格调制 ±20% | ✅ 已裁决 |
| 复核小批 24 例 + 扩表小批 | 按 HIGH_ALPHA_AUDIT_1215 §4/§5.5, 先小批后全量 | 排期待批 |
| damp 重提取 / δ 层2 ±20° / 层3 耦合 | damp 排 LBM 域重设计后; 层2/3 未跑 | 排期中 |
| RL 开训 | 域内即可用 (交接指南 v1.0), 边界=深失速 CY 降权 + damp 保守 + δ ±10° 钳位 | ✅ 可启动 |

## 风洞技术栈 (ver1.0 遗产)

> **历史遗产线** — 2026-12-15 起集中于 `legacy-windtunnel/`。当前主线为镖体数据集 (见上)。
> ver1.0 由**张郭浩**负责实物落地 (3D 打印风机蜗壳/扇面/风洞结构)。

- **[legacy-windtunnel/WindTunnel3D/](legacy-windtunnel/WindTunnel3D/README.md)** — 桌面风洞
  (试验段 300×200×200mm, 目标 25 m/s): 1D 设计 → MATLAB 体素化 → FluidX3D GPU LBM →
  渲染/报告; 与 OpenFOAM 交叉验证 **22.00 m/s 完全一致** (25 m/s 差距=涵道沿程损失)。
  转速稳定窗口实测 790✗/960✓/1080✗/1180✓ rpm。
- **[legacy-windtunnel/FanSim3D/](legacy-windtunnel/FanSim3D/README.md)** — 抽风式离心风机
  (D2=460mm 前弯多叶, 960rpm): 1D 性能模型 → 几何/体素化 → FluidX3D;
  与 WindTunnel3D 经定位器相对引用 (无盘符硬编码)。
- **legacy-windtunnel/openfoam/windtunnel-base / windtunnel-mrf** — 风洞 OpenFOAM 稳态 case
  (五段 blockMesh + MRF 叶轮全域 666k 格): 基线 Q=0.61 m³/s@960rpm, 1180rpm T2 收敛 Q=0.752;
  瞬态 MRF 打通 (2026-10-06), MATLAB 渲染管线 (slices/orbit/transient) 全交付;
  生成器 `legacy-windtunnel/WindTunnel3D/openfoam/gen_openfoam_mrf.m` 单一真源重建。
- **docs/legacy-windtunnel/** — 风洞线文档归档 (git mv 保历史):
  [transient_rotation_plan.md](docs/legacy-windtunnel/transient_rotation_plan.md) /
  [eval_3mm_of.md](docs/legacy-windtunnel/eval_3mm_of.md) /
  [gpu_plan_1101.md](docs/legacy-windtunnel/gpu_plan_1101.md) /
  [delta_early_plan_1104.md](docs/legacy-windtunnel/delta_early_plan_1104.md)。
- 风洞→镖体的传承: **ver1.1 把镖体放进 ver1.0 标定的流场知识之上**, 同一求解器栈
  (FluidX3D/OpenFOAM) 与审计纪律沿用至今 —— 谱系见
  [aeroacoustic_project_versions.md](docs/aeroacoustic_project_versions.md)。

---

*数据出处: 本 README 全部数字来自仓库实测记录 (devlog/ 逐日 + memory/domains/wt/ 事件流,
任何一条可回放到原始日志与脚本)。项目复盘: project_review_* 系列 (跨线)。*
