<!-- updated: 2026-12-19T02:42:00+0800 (dt) -->

# wt 域工作态快照 — 风洞套件工程域

## 现状补（2026-12-19，dt-wt-evt_183）：龙骨 v3 换源
- 曼波小改版 `orig_alu_super.step`（v3）：CAD 级 npz 对账（同弦高，权威）= 41↔41 件、唯一变更 #23 前段静件（z+0.42mm/dV−3.4%），可动件链 #05-08/#14-17/#37-40 逐位不变 ✓。**教训：版本对账必须同弦高同管线，CAD 级优先于 STL 级**（STL 级 ±0.6% 差是三角化参数噪声）。
- `step_to_stl_parts.py` 入库（补一次性脚本未入库账）；cfd_alusuper v3 重出+目检过；J3P_alusuper_* 经 prep 自动吃 v3；v2 STEP 归档 _archive/（gitignore，本机留档）。NUC2 在跑 SMOKE_alusuper=v2（管线闸仍有效），判定批基线等 v3 smoke。commit 81bed14 双机同步。

## 现状补（2026-12-19，dt-wt-evt_182）：判定批基座错误当场抓获 + 新镖 ET 地板
- **🔴 J3P_v1_* 初版误用折叠舵基座**（cad/v1/cfd，10-29 事故同款病根复发！）：d0 行对 935 表差 CL−0.07~−0.15/CD+0.16~+0.28 实锤 → 正解=cfd_geom_multi_parallel（平行顺流+v4 轴，935 同源）。双机错误批次停+归档 *_foldbase_1219，包改 v1p/，assembly body.meshes 修 26 件分立，重发（9559ec0）。**新通则：新批定义必须与主表跨代对拍后才发车（d0 行=免费一致性探针）**。
- **sanjiao 轴向 smoke ET600 判读**：管线/参考点闸全过（米制、Cm=−0.0033、res=1.82 守卫正确报警），收敛闸不过（α=0 尾段摆幅≫均值）→ run_pack 包级 ET 地板（env.ET→SWEEP_ET 只抬不降，85ce954）；新镖判定包+SMOKE=1500，v1 保持 935 分档（5a8afc8 更正）。SMOKE 重跑 ET1500 验证中（qianli）。
- 实况：qianli J3P_v1_dP20（v1p 基座）+ SMOKE_sanjiao ET1500；NUC2 d0/dP10/dM10（v1p 基座）；探针×2 在岗。

## 现状补（2026-12-19，dt-wt-evt_181）：产线大修 + 新镖坐标系归一 + 判定批重发
- **🔴 新镖旧 smoke 实为侧向来流**：三角翼弹轴 Z / 龙骨弹轴 Y，而 make_case 来流恒沿 −x——旧 smoke 几何未归一，S/L_ref 还取成弹长。修=**normalize_dart.py**（a334298）：sanjiao axes(-z,+x,-y) / alusuper (-y,+x,+z)，STEP 世界系 mm→B 系 m，原点=体积加权质心（回读校验 1e-6），操纵面按象限 fin_1..4（1:(+y,+z)…），薄壁件 t_eff<2mm 改名 fin_thin_ 吃 FIN_LEVEL，垫片销剔除；归一几何 **cfd_sanjiao/cfd_alusuper 入 git 为 CFD 真源**（含 assembly/mass_properties/frame.json）。make_case 加弹轴守卫（x 非最长维拒建）。
- **产线修复（6a18fd4）**：post_process 力矩平移符号修正 M(c')=M(c)+(c−c')×F（原反号=模块3预检闸②；v1 com 占位 0 历史表无影响）+ 单位/参考点双守卫（length_unit mm/m + |com−CofR|>3L 拒出表）+ x_layout_mix 通道分解落表 de/da/dr 列；deflect_stl 支持 body.meshes 多件+弹性 helix+mix=null 拒收；test_post_process.py 12 单测过；v1 smoke 回归逐位一致。
- **hinge JSON 回填 evt_176 终版值**（盘上原是 evt_175 作废值）；helix 场与归档验收版逐点对拍 0.015mm；体积账更正 dV≈0.06%/°（旧 +0.08%@15° 复现不出），边应变 ±2.5%@10°/±5.1%@20°，三角翻转 0@≤10°。
- **v1 判定批重发（新混控）**：5 纯俯仰包 J3P_v1_{d0,dP10,dM10,dP20,dM20}（qianli 跑 dP20+dM20 / NUC2 跑 d0+dP10+dM10，每包 4α）；prep_judge_geom.py 按包生成 δ 几何（幂等+舵角标记；**事故**：曾把归一真源 cfd_*/ rmtree 清空，已加两道闸=无 assembly 不碰+只清理生成区 judge_geom/）；三重自愈守望（qianli cron×5min / NUC2 WSL 循环 / 桌面 schtask WT_nuc2_j3_guard×10min），纪律=进程不在≠完成只认 status.json done。
- **NUC2 事故连环**：driver 无声死×3（无留痕→守望补拉）；SUBSET FAILED 全批=set -u 下 subset 子 shell 重复 source bashrc 的 ZSH_NAME 未绑定炸（7db9699 修，qianli 无 /opt 路径故未暴露）；旧 [1,1,1,1] 位形实为纯滚转通道 Cl=−0.031（t1q/v5 两批互证），旧几何封存待裁定是否当滚转通道补跑。
- **消费侧混控落码（44236e0）**：delta_lookup channels_to_fins/fins_to_channels/delta_forces_channels+自测7；dataset_delivery/dev_spec v0.98 更正。
- **新镖 δ 管线打通**：两镖纯俯仰+10° 几何生成+渲染目检过（wt_jobs/tmp/render/j3/*.png）；轴向 smoke qianli 跑中（SURF6/FIN7，sanjiao 网格 1.4M 格）。
- **同步通道**：GitHub 直连超时未推（ahead 21，bundle 通道已同步 qianli/NUC2）；qianli 本地热修 stash 名 pre-evt181 local hotfixes。

## 现状补（2026-12-18，dt-wt-evt_177）：模块 3 判定批发车准备
- **四机实况**：qianli 恢复 (tailscale direct 31.58, 20核/15GB)、NUC2 通 (lenovo@138.50, 12核)、NUC1 未现身、桌面 WSL 9GB 内存不够 v1 大域 snappy (OOM 两次死→v1 移交 qianli)。
- **🔴 make_case insidePoint 弹轴 bug（三段事故链①）**：旧公式 Px=X1+1.5L/Py=CYM+1.2L 假定弹轴=X——龙骨弹轴=Y 时点 (254,234,152) 飞出 blockMesh 域 → snappy 保 9 个不连通区（双板翼减重开口封闭腔）→ p 矩阵奇异 → DIC/GAMG/smoothSolver 全系 FPE。修=bbox 中心 -x 偏 0.35·L（任意弹轴安全）。
- **🔴 垫片销 STL 吞噬（事故链②）**：alusuper part_18-21 = 1.5mm 薄盘定位销，snappy 分辨率下被吞 → patch 消失 → forces 引用失败。修=GEOM 剔除（装配定位销非气动面）。
- **subsetMesh 固化（事故链③）**：topoSet regionToCell(insidePoint) + subsetMesh 主区（剔封闭腔+8 坏单元），已入 run_sweep_v2.sh mesh 段（新镖几何强制走）。
- **smoke 出数**：sanjiao ✅ CL=0.0069/CD=0.423/Cm=-0.224 (NUC2)；alusuper ✅ CL=0.0014/CD=0.456/Cm=-0.0014/Cn=0.228 偏大待审+末段振荡 0.056 (qianli)；v1 ⏳ qianli 跑中 (body_22 patch 警告非致命)。
- **判定批 20 例/款**：JUDGE3_v1/sanjiao/alusuper.json 已定义（V=13，α∈{+10,+15,+20,-5}，δ∈{±10,±Dmax}，16 带舵+4 配对零基准）。前置闸门未清：m_pitch 审计/D_max 实测/δ 位形管线（终版轴+形变场→STL）。
## 现状补（2026-12-16，dt-wt-evt_174/175）：双镖舵面转轴定轴
- **🔴 evt_165 销谱坐标作废**：hinge_report.txt 的坐标是 STEP AXIS2_PLACEMENT_3D 原始点未过 TopLoc（侦察 evt_174 实锤，三角翼侧当年有 C4 反推、龙骨侧无修正）；判据链可复用，坐标一律走 extract_step_v2 世界系重提。
- **🔴 evt_175 定轴版本作废（evt_176 重写）**：12-16 的「Z 轴过摇臂孔」「斜对角(±0.593,±0.593,±0.545)」与龙骨「平行 Y」三个版本全作废（曼波六轮目检连环指正）。终版见下条。
- **铝龙骨 v2 定轴（独立舵面页式翻折）**：舵面=外段 #37-40（贴合缝 0.665mm + 垫片销 #18-21），铰链轴=**平行弹轴 Y** 过垫片心 (±55.2,169.5,±55.2)；三候选 ±30° 扫掠裁决（垫片心 0.33/缝心 0.30/臂径向=自旋悖谬/根部整臂摆 2.62 备选）；传动链实锤=舵机支点 #24/27/29/32 (±17.4,84.9,±19.9) 恰在四臂线延长线上→沿臂径向推拉→力矩轴=Y。旧结论 (±0.50,−0.71,±0.50) 系未变换坐标产物。
- **新判据沉淀**：贴合缝 KD-tree+PCA 判据；扫掠无碰撞+运动副（垫圈/衬套孔）方向一致裁决判据。
- 产物：`wt_jobs/lib/{hinge_sj_v2,hinge_alu_v2}.json` + `render_hinge_v2.py` + `HINGE_AXES_REPORT_v2_1216.md`；目检图 `wt_jobs/tmp/render/HINGE_{sj,alu}.png`（金舵面红轴线蓝轴点，**待曼波目检裁决**）。evt_165 遗留「两款销轴方向差异」就此闭环（差异=旧坐标未变换的假象，v2 系内自洽）。

## 现状补（2026-12-15，dt-wt-evt_167）：新镖体几何线
- **双镖几何真源定稿**：`v2_newdarts/` 三角翼 sanjiao_dart.step（25 solid/365,468 tri/115.2×115.2×218.3mm，弹轴 Z，尾部三排舵翼组 C4 对称）+ 铝龙骨 super **v2**（41 solid/520,210 tri/127×219×127mm，弹轴 Y，对角双板主翼+中段舵机群+四尾角块）。龙骨 v1 归档 `orig_alu_super_v1_archive.step`；v1→v2 改动 = **-X 侧中段三件消失**（3820+2×584 tri，44→41 件）+ 主弹身/双板翼细化，外框 bbox 不变。细节与改动量化表 = `docs/newdarts_cad_pipeline_1215.md`。
- **🔴 提取管线双雷区入档（渲染连环事故根因）**：①三角化节点必须乘 TopLoc 放置变换（不乘全塌局部原点）；②多 solid 拼接面索引必须加顶点偏移（不加全错线垃圾三角）。**防线 = npz↔报告逐件 bbox 对账；渲染看着基本对不可信**（错线三角贴主体糊假象）。翻案：BRepMesh 拒铺 B 样条翼面系假象（逐件细网格 0 拒铺）。工具 = `wt_jobs/lib/extract_step_v2.py` + `render_step_vtk.py`（VTK offscreen 真遮挡）。经验已入 ZCode 项目记忆 step-assembly-extract-lessons。
- **三角翼终版定轴（evt_176）**：真铰链孔 = 舵机板 #04/09/12/15 上的**同心阶梯沉孔系**（五档 r1.97→3.77，深 8mm，盲底）；轴 = **水平 45° 对角（帆展向）**，轴点 = 盲孔底圆心 **(±21.22, ±21.22, 171.46)**，四帆 C4 镜像成 X 形两两平行。摇臂 Z 管=舵机驱动衬套、耳座孔/耳片 r1.35 孔=软固连，均非铰链。切片证据 = BORE_slices.png（沿轴 1-3mm 处 r1.9 环与轴线同心）。
- **铝龙骨终版定轴（evt_176）**：舵面 = 臂外段 #37-40，轴 = **臂径向 4X 对角 (±0.707, 0, ±0.707)**，过贴合缝带心 (±55.74, 169.34, ±55.74)。
- **识别方法论入档**：孔特征必须全方向圆柱拟合（单一方向投影漏斜孔/把孔口投影圆误当截面）；同心阶梯孔系 = 铰链轴承实锤判据；次级件（衬套/软固连孔）先排除再定轴；对称布局机构轴先对齐对称轴。
- 渲染验收：V2{sj,alu}_{ISO,SIDE,TOP}.png 六视图曼波过关（12-15）。注意: 若龙骨 v2 进 CFD/LBM 几何链，走 make_case 派生+力验收，别直接量产。

## 现状（2026-12-05 早，验收第四轮 evt_135~139）
- **主表：`wt_jobs/collect/master_1205.csv` = 630/935（67.4%）零重复**，全部出自审计过的三机表（无层 + 日志正常收尾 + 表行↔results.json 系数一致）；= master_1203 的 502 行（逐行零变化，RL 快照未被污染）+ 128 新行。剩余 305 例（evt_142 更正：原记 295 系把已入主表的 10 例 P14/P15 V10 重复扣除；qianli 102 / NUC1 100 / NUC2 83 / 桌面 20），ETA≈12-07 上午（桌面兜底未接管 P15g1 则 NUC1 拖到 12-07 下午）。
- **单槽排班（12-05 08:12 发车，基准 evt_138）**：三机单槽吞吐均高于双槽 12~21%（内存带宽瓶颈），步数按 |α| 分档 600/1000/1500。qianli NP10×1：P07→P10→P11｜NUC1 NP8×1：P16→P14g1→P15g1（兜底）｜NUC2 NP6×1：P13→P17→P14g2→P14g3→P15g2→P15g3（兜底）｜桌面 NP4×1 小强度：P15g3→P15g1，`wt-desktop-push`（每 2h 隐身）回传结果只补缺。分片=`sweep_packs/make_shards.py`（沿用母包 pack_id 共用目录，d86330f）。
- **🔴🔴 LBM 线：11-10 v4asm 起全部数据作废（evt_137）**——FluidX3D `voxelize_mesh` 内核的"清同速度固体格"逻辑在全静止装配里把先前零件抹掉（旧流程 64990 格 vs 各件单独体素化之和 97261、并集 97259），fin_2 失效之谜终局。**修复已落地**（`wt_jobs/gpu_voxfix_1205/`，qianli `bin/FluidX3D` 即修复版；α0 阻力 ×1.673≈历史 ×1.65 重定标）。作废：T2/T3、st/t4/bf/bvs、Nx² 翻案、δ 批 16 位形、t5/t6、"LBM 是失速区正解"、"fy 手性耦合"。**旧表 546 行的"LBM 对拍<2%"背书同时失效**（对拍本身带 ×1.65 拟合因子）。重跑前先定域设计（N4：镖体首尾顶到进出口边界）+鼻锥薄壁保真度（body_01 双分辨率恒 64~66% 体积）。
- **🔴 产线两起事故已闭环（evt_135/136）**：①qianli 双队列踩踏 3.6 天（12-01 重点火没杀旧队列，我的锅）→ 停机审计去重，150 键全有效，`fleet_ops/ignite.sh` 内建拒双跑；②桌面 WSL 仓库副本停在 11-19（SURF6 带层毒配方）→ 35 行毒数据隔离，副本改浅克隆；NUC 副本与规范版仅注释差异。四机核查工具=`fleet_ops/repo_parity.sh`（待进晨报）。
- **待裁决（下一轮规划）**：①收官 verify_tables + filter-repo + 交付；②LBM 去留裁决——**t7 已出数（evt_144/145）：几何✓、定量✗**（N4 域缺陷主导：弹长=域长 100%、|fx|=动量通量 4.4~4.5×；风轴 CL 斜率 5.8/rad=RANS 2.4 倍；力矩道 α=0 即 119×|fx|=纯阻塞伪量不可比）→ 保留前提=域重设计三件套（evt_145）：①弹长/展向 ≤50~60% 域且 cpm 与域长解耦 ②**BC 重写**（现 TYPE_E 固定速度盒非远场，出口零梯度/侧面 free-slip，真代码工作）③BC 修好后再重跑验证集（91M 格 5070 可容，）——**12-06 凌晨曼波三裁决：①域重设计做、②阻尼暂留+部件法兜底、③δ 重算排期确认，④鼻锥不做（evt_146）**；阻尼导数重提取排在域重设计之后；③**δ 层1 重算**：`delta_table_t1q` 逐行 residual_rel 0.056~0.267 未收敛告警，批/后处理脚本只在 qianli 未入库，口径 L6/L8 与主线 SURF5 不同源——按主线配方重算后再做层2（±20°，铰链 range ±20）。（evt_134 的"自证健康"=未被 LBM 事故波及，**不等于收敛**，逐行 residual_rel 告警仍在。）
- **🔴 阻尼导数同批作废（evt_141）**：`guidance_sim/aero/damp_defaults.json` 的 Cmq=−0.2583 / Cnr=−0.2677 提取自 LBM v4asm 振荡批（残缺几何）；数值暂留（`lookup_aero.py` 运行时依赖，已加 `VOID_SOURCE_20261205` 警示），待曼波裁决：修复几何上重提取 / 实机衰减率标定 / 先用部件法估值。RANS 舵效导数部件法粗估 Cmq≈−0.23~−0.30，同量级但非验证。
- **评审收编（evt_141）**：cross-check 五项全证实；机制表述已纠正（`write_to_device` 无害，插桩第一版错在还原主机快照）；pack_audit 收紧（只放行明确 `addLayers false`）；合并前须加物理验收抽检（逐 α 档对称/光滑性），δ 重算前先做口径对齐 + 批脚本入库。
- **作废声明已落全部挂载点（evt_142）**：`docs/dataset_delivery.md`（damp 行 ×3 + 第 14 行分岔区决议的 LBM 腿撤回）、`docs/aeroacoustic_project_versions.md`（跨引擎互证三条作废 + GPU 管线缺陷行补注）、`project_review_1103`/`architecture_review_1103`/`compute_schedule_1108`/`wt_jobs/GPU_STALL_1125.md` 顶部作废声明、`wt_jobs/INCIDENT_LEDGER_1119_1122.md` C10、`guidance_sim/aero/delta_lookup.py`+`extract_damp.py` 文档串、`wt_jobs/lib/t2_report.py` 文档串、`sweep_packs/make_packs.py` 注释。**铁律：判作废必须落到全部挂载点，只在事件流里宣布不算完**（整理员抓到"说改没改"）。 第二轮（evt_143，异源复核补漏）：仓库根 `README.md` damp 两行、`docs/project_intro_committee.md` 动导数行、`docs/aeroacoustic_project_versions.md` damp 行 + 「CD −0.14%」标签纠正（实为 FVM↔FVM 跨机对拍）、`wt_jobs/ACCEPTANCE_1127.md` 与 `docs/project_review_1028.md` 顶部声明、`docs/new_node_onboarding.md` Nx² 行措辞。
- **工具沉淀**：`sweep_packs/pack_audit.py`（包审计/去重）、`results_import.py`（跨机结果只补缺）、`wt_jobs/fleet_ops/`（16 个运维脚本 + README，含效率基准/速率探针/仓库一致性核查）。

## 历史（2026-11-29 早）
- **🟢 SURF5 复产发车（dt-wt-evt_128，曼波裁方案 A+桌面退编）**：D4v3 验收门 PASS——(V20,α-5,β0) SURF5 配方 CL=-0.2043 vs 旧表 -0.2007（差 1.8%）/addLayers false 确认/**实测 14.5min/例**（比老 33min 快一倍）。修复=make_packs.py 默认 6→5+主线 21 包 JSON（主仓 efb9c02），三机分发 md5 验证；四机作废数据已清（归档 bad_surf6_tables_20261128.tgz 四份保险）。**复产阵型：NUC2 队列 7 包 np6（P01s3 P01s4 P04 P05 P12 P13 P17）+qianli CPU 队列 7 包 np9（P01s1 P06 P07 P10 P11 P14 P15）+桌面退编**；NUC1 离线待归队（sync_tmp 已在其 D:）。ETA 锚：双机 ~4 天出全 935，核心区（P01s*+P02~04）先行可支撑 RL 提前开训。
- **🔴 二次伤亡：T1 锚点线同中毒（evt_128）**：qianli 上 9 天高龄 TA20/TA15 队列（np15 双槽）SURF_LEVEL=6=同样 layers 毒——TA15/TA20 各 21 行白算，已杀线。**舵效层1 delta_table_t1q + damp 实装值（Cmq/Cnr）上游口径待复核=新增待办**。
- **排障新雷入档**：①printf `\\\n` 转义经 Bash 工具层叠被吃→脚本里长命令续行烂掉（127 真凶，nSURF_LEVEL=5 铁证）——**远程脚本一律 Write 工具直写+export 分行，禁 printf 长格式串**；②NUC2 schtasks /run 与 PS Start-Process 均有假运行黑历史（11-19 同款），**必杀通道=paramiko Start-Process 隐窗 wsl.exe（ignite_nuc2.py 模板入 wt_jobs/tmp/）**。
- **🎯 产线暂停根因闭环（dt-wt-evt_125/126/127）**：曼波"是不是搞混两套镖体"一问彻查→fin 输入逐位相同（evt_124 作废）→forces.dat 铁证→D1（弱升力=收敛真稳态）→D3v2（唯一变量 layers 关掉恢复 65%）=**鳍边界层退化闷死壁面函数物理实锤**。旧表 546+643 行（SURF5）相对可信（LBM 对拍<2%）。 **【2026-12-05 更正：括号里的 LBM 背书作废（evt_137）；"相对可信"的现行依据 = D3v2 力验收 + SURF5↔SURF6 无层升力一致】**
- **四机产线恢复日（dt-wt-evt_122，11-28）**：桌面三层拉起体系破案（wt_dynamic_compute 2min 在场杀/10min 拉回 + watchdog 10min + queue bat）；收编无主 P08/P14；NUC1"躺平"=fleet 扫描硬编码盲区误判；NUC2 僵尸 P06 已杀；双 NUC watchdog v3 落地（探活出码，拉起走 schtasks 任务通道）。**dynamic RESUME 静默失败×2 根因未定（待办）**。
- **qianli GPU 排班拉满（dt-wt-evt_123，11-28）**：WT_qianli_guard Disabled 13 天已复活+t[2-9] 修补；t4_queue.sh 65 例发车（st2a α1.25° 加密+st2b seed 统计；P0 门过，实测 ~2-4min/例）。t4 产出=solver 分歧案的 LBM 独立对照锚。
- **主表进度：master_1128.csv = 509/935（54.4%）——但全部出自待判决的新管线**；旧表 546+t1 链不在其中。晨报近零 CL WARN=判据问题已知。
- **旧镖体轴向识别事故修正（evt_093，11-27）**：真飞行轴=X 238.7mm（Z=展向误判已翻）；CP(机身+4舵面)=-14.1mm/CG=+1.5mm/裕度 proxy +15.6mm；⚠与 CFD Cm_α=+0.360 矛盾以 CFD 为准——**注意：CFD 侧数字现又被 fin 分裂案波及，引用旧表导数时先过几何口径**。报告=wt_jobs/tri_dart/OLD_DART_AXIS_REVIEW_1127.md。
- **三角翼制导镖压心口径事故修正（evt_092，11-27）**：v3 湿面积 CP(δ=0)=106.6mm(61.7%L) 带 100~120；CG 密度敏感性 k=1~4 带内 101.2~113.7 **真值待称重**；可动舵面按 δ 位形+舵效走 CFD δ 扫描。报告=wt_jobs/tri_dart/CP_ANALYSIS_REPORT_1127.md。

## 2026-11-19 快照
- **T0 全表 546/546 达成（2026-11-15，M1 完结）**；舵效加急批 `delta_table_t1q.csv`（10 位形@V20/α0/β0, L6/L8）已入库 + `delta_lookup.py` delta-mode 查表实装（914a157）。
- **damp 实装值 = Cmq −0.2583 / Cnr −0.2677 / Clp null**（tfixed + 2026-11-16 P1-1 归一口径修正 ×2.9372，extract_damp 守门 ±10%；旧值 −0.0879/−0.0911 是 11-14 误用旧表头归一——文档已于 11-19 全线回写）。
- **P01 四机分片发车（11-19）**：V10-20 扩域 17 包/935 例；endTime 3000 触发已收窄 FIN_LEVEL≥8（961bf46，P01 FIN=7 曾被误伤）；desktop WSL = P01s4（vmIdleTimeout 停用 + setsid nohup 托管）。
- **11-19 全仓文档一致性审计+修复（evt_090，曼波单）**：24 文件 50+ 处；含 onboarding NUL 字节修复（工具链拒读根因）、七键→六键措辞、AUTOPILOT 产线例外注记。历史快照文档一律未动。
- 值班体系：FleetMonitor 30min + MorningReport 4AM + ZCode 每小时巡检（55 例齐自动 collect+verify）。

### 2026-11-08 快照（历史，部分数字已被上节取代）
- **T0 扩格批：370/546（V20-25 目标网格 269 done，ETA ~11-13 深夜-11-14）**。11-08 手术后引擎健康：新 runner OUT_CSV=t0_table（environ 实证）、SWEEP_V=20-25、chain/reaper/harvest 三防在岗。表落地链已修复。
- T2 GPU 229 例收官、T3 队列完成（对拍 <2% 已入档）。**【2026-12-05 作废 evt_137：该批 LBM 数据与"对拍<2%"均无效】**
- 观察台流线管线**终版语义**（11-06 曼波裁定落地）：
  - 数据源 = qianli 收割 daemon（引擎出活瞬间 reconstructPar -latestTime → foamToVTK → sl_v3 积分 → json），rsync 增量拉到 wt_jobs/www/poses/（现 43 个真收敛场）。
  - pickPose = **最近可用收敛姿态 + readout 徽标明示姿态差**（>1.26° 显示 "姿态差 x°"，不冒充精确）；精确命中时徽标 "真实 CFD 场 case_xxx"。
  - 渲染 = Tube（CatmullRom→TubeGeometry）顶点色 aeroJet **单线渐变**（perRing=6 环序采样，11-06 根治旧除数错的全线单色假象）；体内点径向投影连续贴体层；密度 MAXL=400 抽稀；surf 饱和率门控（>80% 纯红=坏代自动弃用，等 sl_v3 jet 修复后新收割代恢复）。
- 均匀场数据已判死：11-05 03:xx b11 批 51 文件（整 V20 系+V21_a-15_b-10）是 t=0 初始场积分（没 reconstructPar），双端归档（本地 poses_archive/uniform_b11_residual/ + qianli ~/sweep_t0v2/streamlines_uniform_archive/）。
- **静稳定性实测翻案+五雷全修（11-06 晚，曼波"都修"）**：T0 快照 202 行回归 → Cm_α=+0.360/rad、Cn_β=−0.434/rad **双轴强静不稳**（推翻 11-01 体检 −0.103 小样本估计与折叠舵锚定 +0.0026）；dev_spec/delivery/fidelity 三文档修订 rg 零残留；post_process.py S_REF/L_REF 静默兜底（1.71x 事故残留）→ 缺键 RuntimeError 守卫，qianli 489 case 缺键=0 热同步完成；表合成语义判定定稿（联合位形总系数，查表即真值）。
- **观察台 3D 渲染抢救（11-06 晚，曼波"很烂看看怎么抢救"）**：33 条体检（3🔴+9🟠+20🟡）→ P0 六修 + P1 四修 + 顺手三修；harness 35 pass+浏览器实测全绿。**ssh_cat base64 化**（wsl.exe GBK 编码桥中文必乱）。**P2 拆分已落地（11-08 工位交付待回归）**：dashboard.html 1242→597 行 + wt3d_core/flow/readout 三文件 + Tube 合并几何（draw call 400→2）+ 触摸/惯性/ResizeObserver + 版本锁定 + 追加 4 项修复（mesh 重试清理/流线自动补/paintSurfaceSpeed 改名/恢复时序抢跑根治）。
- **表落地链断裂+手术（11-08，曼波"验收仿真进度"揭出）**：11-05 01:41 内联启动缺 OUT_CSV → 168 行 V21-24 + 44 行旧网格重跑落错表（aero_table.csv 默认路径）；runner 判重集启动时冻结 → 必然再浪费 158 例重跑。手术：杀 chain→杀 runner→清残骸→recover_table 回填 168 行（顺修其 positional case 潜伏雷）→全 env 重启（environ 实证 OUT_CSV=t0_table）。**隔离裁决：搁浅表 44 例重跑批系统性异常（CD 中位比 1.82+Cm 反号+GAMG 崩溃栈，口径/几何 v4 双排除，剩余嫌疑 ET=1500 硬编码漂移）→ audit-only 不进主表，13 例 V25 真新工况同批隔离（新 runner 自动正规重跑）**。qianli run_sweep_v2.sh 与本地漂移（行号+ET=1500 硬编码 vs 600/1000/1500 分档）——运行中不可改，T0 出全后同步 canonical。

## 已验证结论
- **验收铁律**：交付前必须浏览器实测（本环节曾三连翻车：语法炸/数据混/徽标误报）；IAB 后台 document.hidden 冻结 rAF，用页面调试口 __renderOnce 单帧截图验收。
- **数据质检方法**：近体环带 (r<0.10) 速度谱——真收敛场 min<15 有减速层、max>27 有加速；均匀场残骸全谱 v≈V 零梯度。hasLayer 已改全线扫描+加载缓存（旧版只扫中间线假阴性）。
- V 域 [20,25] 跨 V <1%（流线显示层 V 钝感）；aeroJet 四段非线性色标 v<10 深青→29 橙红。
- **静稳导数实测（11-08 370 行复核+异源交叉复核，取代 11-06 口径）**：CL_α=+2.408/rad（R²=0.998）、**Cm_α 分段 +0.60/rad（|α|≤5° 线性区 R²=0.996）→+0.21/rad（5~10°，α≈−5° 有 3× 拐折；RL 小扰动线性化用 0.60，单值 +0.35 是混合平均）**、Cn_β=−0.434/rad（R²=0.993）、CY_β=−2.311/rad；镜像判据全过；β=±15 失速回落。**斜率锚只覆盖负 α 半侧**（正 α 侧随扫气补齐复核）。全部相对占位 com(0,0,0)，实机称重后 recompute_cm 零重跑刷新。
- **表合成语义（11-06 定稿）**：aero_table 存 (V,α,β,δ) 联合位形总系数——姿态项与舵效项的合成发生在 CFD 全场求解，查表插值即闭环真值（spec「Cmδ 由表差分」铁证）；"下一瞬间"由 MuJoCo 积分；动导数不在表内（damp 外挂待标定，准定常 k≈0.06 成立）。
- **域事件 ID 续号铁律（11-10 撞号事故）**：**续号前必须先 tail events.jsonl 看最大号**——曼波多会话并行同机写作时，本会话上次最大号≠当前最大号（048 已被昨日并行会话占用，本会话盲续撞号，已改号 049 修复）。
- ~~Nx² 晶格标度律（p=−2.001）不变；长时序 α12.5° 定常吸引子定案。~~ **【2026-12-05 作废】两条都是 LBM 残缺几何批的结论（evt_137）——Nx² 标度律本身是量纲恒等式仍适用，但 p=−2.001 的实测与"定常吸引子"待修复几何重跑后再立。**
- MSYS 调 wsl/scp/robocopy 必须 MSYS2_ARG_CONV_EXCL='*'；多层引经 wsl.exe 传 ssh 命令易碎——复杂远程操作一律落脚本 scp 上去跑。

## 待办
- **run_sweep_v2.sh E1 守卫死码修复**（evt_091 verifier 实证：L15 先赋默认值致 L18 `${OUT_CSV+x}` 永真——缺 OUT_CSV 直跑仍静默写 aero_table.csv；修法=守卫提到默认赋值前；产线 run_pack 恒显式设 OUT_CSV 不受影响；**需与四机 md5 纪律协同**，D 盘改不碰 /root/work 在跑副本）。
- run_sweep.sh L8 预存语法雷（bash -n FAIL，尾部裸引号——v1 已标遗留勿直跑，低优先）。
- **recover_table.py 补 --mass-props 与引擎同参**（11-19 审计存疑首雷：当前靠 com_B=[0,0,0] 占位巧合成立，实机称重后回填行 Cm 口径会静默分裂——代码行为改动，待曼波点头）。
- fleet_monitor.sh / morning_report.sh / accept_scan 三脚本无仓库实体（schtasks 注册无落盘），灾后不可照文档重建——建议入库。
- NUC1/NUC2 同 hostname DESKTOP-0L9S7C0（fleet 报告靠人肉标签区分，按 hostname 的自动逻辑会混）。
- **V20 层重跑裁决（待曼波）**：V20 收敛场随旧批 processor 清理丢失，重收割需重跑 91 例（引擎 ETA 拉长）；V21_a-15_b-10 同失。
- V20_a-2.5_b0 收割后消失存疑（磁盘 230G 充裕，非配额；daemon done 表已标，暂弃）。
- 收割覆盖随引擎扩展（现 α -15~-2.5，滑块高 α 姿态走姿态差徽标）。
- ③ Cp 压力 LUT（foamToVTK 加导 p 场，表面色对齐压力语义）+ ② 生成端 rake/RK4/SDF（牛图残余项）。
- A 方案舵效层：δ 分档 audit 插队件（T0 出全前写好），曼波"非向心力矩"需求等 δ 数据。
- **舵效层2/3 未跑**（delivery L66 口径）——层2 单舵 ±10/±20°×4舵、层3 耦合校验到位前 RL 只能飞"舵全零"。
- rho=1.225 静默兜底两处低危待裁决（post_process L113 / recompute_cm L68，同款守卫化可选）。
- MuJoCo 力注入约定待两边对齐会冻结（mujoco_alignment_questions.md §2）；recompute_cm 等实机称重。
- **观察台 P2 拆分在跑（11-08 重启）**：上轮会话工位跨天未交付（wt3d_*.js 磁盘无），已重派 dev-worker（三文件拆分 core/flow/readout + Tube 合并 400→10 draw call + 触摸/惯性 + 版本锁定 + 追加 5 项修复：mesh 重试链清理/流线自动补/paintPressure 改名/ResizeObserver 根治恢复时序 resize 抢跑）。**落地后必须主会话浏览器全量回归**（状态持久化/多角度导帧/流线粒子分层/箭头可见性）。
- **仪表台=随用随开改制（曼波 11-07 定，非故障）**：WT_dashboard 任务经 `j2_task_disabled.flag` 闸门有意禁用，入口=`j2_open.bat`（幂等：8123 未监听→隐藏拉起 httpd `--idle-exit 30`→开浏览器），页面关闭 30min 后服务自清。11-08 我手工拉起的无参长驻实例是异类（闲置退出机制没装），04:41 被外部终止属预期生命周期。
- 阶段一审查发现（11-08 verifier，已折进 P2）：mesh 重试链 initAeroFX 重跑不清理旧对象[中危·预存]/流线"自动补"无实现[低危]/paintPressure 命名残留[低危]/pagehide+beforeunload 双钩冗余[信息·无害]。
