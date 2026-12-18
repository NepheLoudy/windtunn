# δ 位形管线设计稿 — 新镖体（三角翼 / 龙骨 super v2）舵效批几何生成

> 2026-12-18 | evt_177 判定批准备后续 | 对接模块 3 v1.1 §5.4（δ∈{±10°, ±D_max}）

## 1. 与旧镖体 (v1) 管线的差异

v1 用 `deflect_stl.py --de/--da/--dr` + `airframe_assembly.json`（铰链轴 v1.1）：
4 片舵是独立 solid（fin_1..4），绕装配 JSON 里的 hinge_line 旋转即可。

新镖体不能直接套用，因为：

| 镖体 | 舵面结构 | δ 几何来源 |
|---|---|---|
| 三角翼 (sanjiao) | 翼舵同面：帆板 #05/19/20/21 **根部带弹性**，凸耳软固连（螺丝孔固定于翼面），转轴 = 帆展向 45° 对角（盲孔轴） | **helix 渐进形变场**（绕轴角度 θ·w(d)，w=smoothstep(d/25mm)，锚点=凸耳孔心 3mm 内固定） |
| 龙骨 super v2 (alusuper) | 独立舵面页式翻折：外段 #37-40 绕臂径向 4X 对角轴 | **刚体旋转**（绕轴点 (±55.74,169.34,±55.74)，轴 (±0.707,0,±0.707)），无弹性 |

## 2. 三角翼 δ 位形生成流程（每 δ 一套 STL）

```
输入: sanjiao_dart STEP → OCP 提取 (extract_v2_fixed.py, 世界坐标)
  1. 帆板 solid 分离: #05(−x+y)/#19(−x−y)/#20(+x−y)/#21(+x+y) + 附着件(摇臂/耳座/舵机板)
  2. 每帆板顶点集 V_fin 应用 helix 形变:
       V' = pt + (V−pt)·cos(θ·w) + (ax×(V−pt))·sin(θ·w) + ax·((V−pt)·ax)·(1−cos(θ·w))
       pt = 盲孔底圆心 (帆根), ax = 帆展向对角, w = smoothstep(dist(V, anchor)/25mm)
       anchor = 软固连通孔心 (±32.8, ±32.9, 164.8)
  3. 弹身/骨架/尾组其余件不动 (w=0)
  4. OCP BRepRep 或直接三角面写回 STL (per-part, 命名保持 part_XX 对应)
  5. 4 帆同步偏转 = 纯俯仰位形 m_pitch (X 布局 4 帆同向翻)
```

## 3. 龙骨 super v2 δ 位形生成流程

```
  1. 舵面 solid 分离: #37-40 (外段) + 垫片销 #18-21 已剔除 (装配定位销)
  2. 刚体旋转: V' = pt + Rot(ax, θ)·(V−pt), pt = 贴合缝带心, ax = 臂径向
  3. 其余件 (弹身/衬套/中段/双板翼) 不动
  4. 写回 STL
```

## 4. 管线接口（与 judge3_v2_driver 对齐）

```
geom_stl_delta.py <dart_type> <delta_deg> <out_dir>
  dart_type ∈ {sanjiao, alusuper}
  生成: out_dir/part_XX.stl (全部 41/25 件, 舵面件已按 δ 偏转)
判定批 driver 改造: for D 循环里调 geom_stl_delta.py 替代 deflect_stl.py
```

## 5. 验收门（每 δ 位形必查）

1. 锚点/固定件位移 = 0（形变场连续性）；
2. 舵面与其余件最小间隙 > 0（无穿模；sanjiao 需查凸耳-弹身带）；
3. patch 名单完整（snappy 无 'Cannot find patch'）；
4. δ=0 位形与 smoke 几何逐位形对拍（MD5 或体积差 <0.1%）。

## 6. 待办

- [ ] geom_stl_delta.py 实现（sanjiao helix 场已验证于 sj_elastic_d15_v2.npz）；
- [ ] alusuper 刚体旋转版（简单，先做）；
- [ ] 三角翼 helix 场（需 OCP 顶点级写回 STL — 用 extract_v2_fixed 管线反写）；
- [ ] δ=0 对拍 + 判定批 driver 接入。
