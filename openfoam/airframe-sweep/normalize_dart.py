#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""新镖体几何归一: STEP 世界系 (mm, 装配原点) → CFD 管线 B 系 (m, 原点 = 体积加权质心)

evt_181 (2026-12-19): 三角翼弹轴 Z / 龙骨弹轴 Y, 而 make_case.sh 来流恒沿 -x —— 两镖 smoke 实为
「侧向来流」位形 (S_ref/L_ref 也误取弹长)。新镖任何 CFD 发车前必须先过本脚本。

    python3 normalize_dart.py --dart sanjiao [--stl-dir DIR] [--out DIR] [--axes "-z,+x,-y"]
    python3 normalize_dart.py --dart alusuper

输出 <out>/:
    fin_1..4.stl            操纵面, 象限编号 1:(+y,+z) 2:(+y,-z) 3:(-y,-z) 4:(-y,+z) (与 v1 同约定)
    fin_thin_<name>.stl     薄壁件 (t_eff=2V/A < THIN_MM) —— fin_ 前缀让 make_case 给 FIN_LEVEL, 防薄板被粗网格吞漏
    part_*.stl / <name>.stl 其余件, 名字保持
    airframe_assembly.json  铰链轴 (B 系, m) + 弹性锚点 (三角翼 helix 场) —— deflect_stl.py 直接可用
    mass_properties_<dart>.json  com_B=[0,0,0], length_unit=m —— post_process --mass-props / MuJoCo 同一份
    frame.json              变换矩阵 + 源系质心 + 舵面映射 (MuJoCo 侧对齐用)

约定: x_B = 飞行方向 (鼻端); 操纵面正舵偏 = 绕外径向铰链轴右手正转 (v1 同款);
      X 布局通道 (v1 evt_179 实测): 纯俯仰 [+,+,-,-] / 纯偏航 [+,-,-,+] / 纯滚转 [+,+,+,+] / 零位 [+,-,+,-]。
依赖: 仅标准库。
"""
import argparse
import json
import math
import os
import struct
import sys

THIN_MM = 2.0
S_MM2M = 1e-3
# 预设 (2026-12-19): 轴映射 B←STEP; "下" 的依据见 up_hint (X 布局主气动面对滚转方位不敏感, 小件方位待曼波确认)
PRESETS = {
    "sanjiao": dict(
        stl_dir="cad/v2_newdarts/stl_sanjiao", out="cad/v2_newdarts/cfd_sanjiao",
        axes="-z,+x,-y",            # x_B=-z_S (鼻端 -z)  y_B=+x_S  z_B=-y_S
        up_hint="z_B=-y_STEP: 鼻段/前身件 part_03 向 -y 侧外扩 (y -30.8~+16.1, 半径 17.8) = 发射钩/滑橇侧 → 判为下; 待曼波确认",
        fins=["part_05", "part_19", "part_20", "part_21"],
        exclude=[],
        hinge_json="wt_jobs/lib/hinge_sj_v2.json", hinge_prefix="fin",
        elastic=True, range_deg=[-20.0, 20.0],
        step_axis="Z (鼻端 -z, 帆/尾组 z 154~190)",
    ),
    "alusuper": dict(
        stl_dir="cad/v2_newdarts/stl_alusuper_v4", out="cad/v2_newdarts/cfd_alusuper",   # v4 (12-21: 前段 #23 重做→#22/#24 拆分, +新件 #30-32; 可动件 37-40→41-44, 垫片销 18-21 号不变; 45 件)
        axes="-y,+x,+z",            # x_B=-y_S (鼻端 -y)  y_B=+x_S  z_B=+z_S
        up_hint="z_B=+z_STEP: 默认 (主气动面 4X 对称, 无可信的上下特征); 待曼波确认",
        fins=["part_41", "part_42", "part_43", "part_44"],
        exclude=["part_18", "part_19", "part_20", "part_21"],     # 垫片销 (1.5mm 薄盘): snappy 吞 → patch 消失 → forces FPE
        hinge_json="wt_jobs/lib/hinge_alu_v2.json", hinge_prefix="arm",
        elastic=False, range_deg=[-20.0, 20.0],
        step_axis="Y (鼻端 -y, 尾组 y 169~189)",
    ),
}


def read_stl(path):
    with open(path, "rb") as f:
        data = f.read()
    n = (len(data) - 84) // 50
    if len(data) >= 84 and 84 + 50 * n == len(data) and data[:5].lower() != b"solid":
        tris, off = [], 84
        for _ in range(n):
            v = struct.unpack("<12fH", data[off:off + 50])[3:12]
            tris.append(((v[0], v[1], v[2]), (v[3], v[4], v[5]), (v[6], v[7], v[8])))
            off += 50
        return tris
    tris, cur = [], []
    for line in data.decode("utf-8", "ignore").splitlines():
        s = line.split()
        if s and s[0] == "vertex":
            cur.append(tuple(float(x) for x in s[1:4]))
            if len(cur) == 3:
                tris.append(tuple(cur))
                cur = []
    if not tris:
        raise ValueError(f"{path}: 无法解析为 STL")
    return tris


def write_stl(path, tris):
    with open(path, "wb") as f:
        f.write(b"binary STL (normalize_dart.py, B frame, m)".ljust(80, b" "))
        f.write(struct.pack("<I", len(tris)))
        for a, b, c in tris:
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            f.write(struct.pack("<12fH", nx / ln, ny / ln, nz / ln, *a, *b, *c, 0))


def props(tris):
    """有向体积 / 质心 / 表面积 / bbox (闭合网格)。"""
    v6 = cx = cy = cz = area = 0.0
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    for a, b, c in tris:
        for p in (a, b, c):
            for j in range(3):
                lo[j] = min(lo[j], p[j])
                hi[j] = max(hi[j], p[j])
        d6 = (a[0] * (b[1] * c[2] - b[2] * c[1])
              - a[1] * (b[0] * c[2] - b[2] * c[0])
              + a[2] * (b[0] * c[1] - b[1] * c[0]))
        v6 += d6
        cx += (a[0] + b[0] + c[0]) * d6
        cy += (a[1] + b[1] + c[1]) * d6
        cz += (a[2] + b[2] + c[2]) * d6
        e1 = [b[j] - a[j] for j in range(3)]
        e2 = [c[j] - a[j] for j in range(3)]
        cr = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]]
        area += 0.5 * math.sqrt(sum(x * x for x in cr))
    s = 1.0 if v6 >= 0 else -1.0
    V = abs(v6) / 6.0
    # 质心公式对绕序不变: v6 与 cx/cy/cz 同号, 直接除即得真质心 (2026-12-19 verifier 修正:
    # 旧式乘 sgn 会把内向绕序件的质心翻负)
    cen = [cx / (4.0 * v6), cy / (4.0 * v6), cz / (4.0 * v6)]
    return V, cen, area, lo + hi


def parse_axes(spec):
    """'-z,+x,-y' → 3x3 旋转矩阵 R (p_B = R·p_S)。行 = B 轴, 列 = STEP 轴 x,y,z。"""
    R = [[0.0] * 3 for _ in range(3)]
    letters = "xyz"
    for i, tok in enumerate(spec.split(",")):
        t = tok.strip().replace(" ", "")
        sgn = -1.0 if t.startswith("-") else 1.0
        j = letters.index(t[-1])
        R[i][j] = sgn
    det = (R[0][0] * (R[1][1] * R[2][2] - R[1][2] * R[2][1])
           - R[0][1] * (R[1][0] * R[2][2] - R[1][2] * R[2][0])
           + R[0][2] * (R[1][0] * R[2][1] - R[1][1] * R[2][0]))
    if abs(det - 1.0) > 1e-12:
        raise SystemExit(f"轴映射 {spec!r} 不是正当旋转 (det={det:+.3f}) — 拒绝: 归一不能含镜像")
    return R


def apply(R, p, s=1.0, off=None):
    """p_B = R·(p_S − off) · s — off 是源系 (STEP mm) 里的平移, 必须先减再旋转。"""
    q = [p[j] - off[j] for j in range(3)] if off else list(p)
    q = [sum(R[i][j] * q[j] for j in range(3)) for i in range(3)]
    return [x * s for x in q]


QUAD = {(1, 1): 1, (1, -1): 2, (-1, -1): 3, (-1, 1): 4}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dart", required=True, choices=sorted(PRESETS))
    ap.add_argument("--stl-dir", default=None, help="覆盖预设源目录 (mm, STEP 世界系)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--axes", default=None, help='覆盖轴映射, 如 "-z,+x,-y" (x_B,y_B,z_B ← STEP 轴)')
    ap.add_argument("--thin-mm", type=float, default=THIN_MM)
    a = ap.parse_args()
    P = dict(PRESETS[a.dart])
    SWEEP = os.path.dirname(os.path.abspath(__file__))          # openfoam/airframe-sweep/
    REPO = os.path.dirname(os.path.dirname(SWEEP))
    src = a.stl_dir or os.path.join(SWEEP, P["stl_dir"])
    out = a.out or os.path.join(SWEEP, P["out"])
    R = parse_axes(a.axes or P["axes"])

    names = sorted(f[:-4] for f in os.listdir(src) if f.lower().endswith(".stl"))
    excl = set(P["exclude"])
    fins_src = [f for f in P["fins"] if f not in excl]
    tris = {n: read_stl(os.path.join(src, n + ".stl")) for n in names if n not in excl}
    pr = {n: props(tris[n]) for n in tris}
    Vtot = sum(pr[n][0] for n in tris)
    if Vtot <= 0:
        raise SystemExit("总体积 <= 0 — STL 法向/闭合性有问题")
    C_S = [sum(pr[n][1][j] * pr[n][0] for n in tris) / Vtot for j in range(3)]

    def T(p):
        return apply(R, p, S_MM2M, C_S)

    def Tv(p):      # 向量 (轴方向): 只旋转, 不平移缩放
        return apply(R, p)

    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        if f.lower().endswith(".stl"):
            os.remove(os.path.join(out, f))

    mapping, thin = {}, []
    for n in tris:
        if n in fins_src:
            continue
        V, cen, area, bb = pr[n]
        t_eff = 2.0 * V / area if area else math.inf
        new = f"fin_thin_{n.split('_')[-1]}" if t_eff < a.thin_mm else n
        if new != n:
            thin.append((n, t_eff))
        mapping[n] = new + ".stl"
        write_stl(os.path.join(out, new + ".stl"), [[T(p) for p in tri] for tri in tris[n]])

    # 操纵面: 按 B 系象限编号 (与 v1 同约定)
    fin_map = {}
    for n in fins_src:
        cen_B = T(pr[n][1])
        key = (1 if cen_B[1] >= 0 else -1, 1 if cen_B[2] >= 0 else -1)
        k = QUAD[key]
        if k in fin_map:
            raise SystemExit(f"两片操纵面落在同一象限: {fin_map[k]} 与 {n}")
        fin_map[k] = n
        mapping[n] = f"fin_{k}.stl"
        write_stl(os.path.join(out, f"fin_{k}.stl"), [[T(p) for p in tri] for tri in tris[n]])

    # 铰链轴 → B 系
    with open(os.path.join(REPO, P["hinge_json"]), encoding="utf-8") as f:
        H = json.load(f)
    by_solid = {}
    for key, v in H.items():
        if key.startswith(P["hinge_prefix"]) and isinstance(v, dict):
            by_solid[v.get("solid") or v.get("rudder_solid")] = (key, v)
    surfs = []
    for k in sorted(fin_map):
        n = fin_map[k]
        solid = int(n.split("_")[-1])
        key, v = by_solid[solid]
        pB = T(v["point"])
        aB = Tv(v["axis"])
        ln = math.sqrt(sum(x * x for x in aB))
        aB = [x / ln for x in aB]
        s = {"name": f"fin_{k}", "mesh": f"fin_{k}.stl", "source_part": n, "hinge_source": key,
             "hinge_line": [pB, [pB[i] + aB[i] * 0.02 for i in range(3)]], "hinge_axis": aB,
             "range_deg": P["range_deg"]}
        if P["elastic"]:
            el = H["elastic"]
            an = el["anchor_fin5_mm"]
            cen_S = pr[n][1]
            sx = 1.0 if cen_S[0] >= 0 else -1.0
            sy = 1.0 if cen_S[1] >= 0 else -1.0
            s["elastic"] = {"anchor": T([sx * abs(an[0]), sy * abs(an[1]), an[2]]),
                            "r0": el["r0_fix_mm"] * S_MM2M, "r_far": el["R_far_mm"] * S_MM2M,
                            "note": "helix 渐进旋转场 (evt_176): 锚点=帆根凸耳软固连通孔心, 邻域钉死, 远场整角刚转"}
        surfs.append(s)

    # 回读校验: 写出件体积加权质心必须落在原点
    Vw = Cw = 0.0
    Vw = 0.0
    Cw = [0.0] * 3
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    for fn in sorted(set(mapping.values())):
        V, cen, area, bb = props(read_stl(os.path.join(out, fn)))
        Vw += V
        for j in range(3):
            Cw[j] += cen[j] * V
            lo[j] = min(lo[j], bb[j])
            hi[j] = max(hi[j], bb[3 + j])
    Cw = [x / Vw for x in Cw]
    ext = [hi[j] - lo[j] for j in range(3)]
    # 容差 1 µm: STL 是 float32, 0.2 m 量级坐标的量化误差 ~1e-7 m, 物理上可忽略
    if max(abs(x) for x in Cw) > 1e-6:
        raise SystemExit(f"回读质心不在原点: {Cw}")
    if not (ext[0] >= max(ext[1], ext[2]) - 1e-9):
        raise SystemExit(f"弹轴守卫预检失败: 归一后 x 向 {ext[0]:.4f} 不是最长维 {ext}")

    asm = {
        "version": "v1.0 (normalize_dart.py, evt_181)",
        "dart": a.dart,
        "frame": "B: x 前弹轴 (飞行方向), y 右, z 下, 右手系; 米制; 原点 = 体积加权质心 (均匀密度几何代理)",
        "source_step_frame": f"STEP v2 世界系 mm, 弹轴 {P['step_axis']}; 装配原点≠质心",
        "body": {"meshes": sorted(set(mapping[n] for n in tris if n not in fins_src))},
        "control_surfaces": surfs,
        "mix_convention": ("X 布局四舵独立角 δk (fin_k 象限 1:(+y,+z) 2:(+y,-z) 3:(-y,-z) 4:(-y,+z), 正角=绕外径向铰链轴右手正转); "
                           "通道 = post_process.x_layout_mix: 纯俯仰[+,+,-,-] 纯偏航[+,-,-,+] 纯滚转[+,+,+,+] 零位[+,-,+,-] "
                           "(v1 evt_179 实测; 新镖同编号约定, 待其单舵数据复核)"),
        "up_hint": P["up_hint"],
    }
    json.dump(asm, open(os.path.join(out, "airframe_assembly.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    mp = {
        "_readme": "几何质量属性 (normalize_dart.py: 全部外露件体积加权, 均匀密度代理) — 质心 = STL 原点",
        "_convention": "B 系 (x 前弹轴, y 右, z 下), 单位 kg / m / kg·m²; com_B=[0,0,0] ⇒ CofR=原点 即质心, post_process 平移量恒 0",
        "_geometry_origin": "几何 STL 原点 = 体积加权质心 (normalize_dart.py 归一时已平移)",
        "_status": "GEOMETRIC_UNIFORM_DENSITY (2026-12-19 evt_181) — 真实质心以实机称重/支点法为准; 改质心走 recompute_cm 零重跑链",
        "dart": a.dart,
        "length_unit": "m",
        "com_B": [0.0, 0.0, 0.0],
        "volume": Vw,
        "bbox": lo + hi,
        "extent": ext,
        "parts": {n: {"file": mapping[n], "volume_m3": pr[n][0] * 1e-9,
                      "centroid_S_mm": [round(x, 4) for x in pr[n][1]]} for n in tris},
    }
    json.dump(mp, open(os.path.join(out, f"mass_properties_{a.dart}.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    frame = {
        "dart": a.dart, "axes": a.axes or P["axes"],
        "p_B = R·(p_STEP_mm − com_STEP_mm)·1e-3 (先平移后旋转, 与 apply() 一致)": True,
        "R": R, "scale_mm_to_m": S_MM2M,
        "com_STEP_mm": [round(x, 6) for x in C_S],
        "volume_mm3": Vtot,
        "bbox_STEP_mm": [min(pr[n][3][j] for n in tris) for j in range(3)] + [max(pr[n][3][3 + j] for n in tris) for j in range(3)],
        "bbox_B_m": lo + hi,
        "fins": {f"fin_{k}": {"source": fin_map[k], "hinge_point_B_m": [round(x, 6) for x in s["hinge_line"][0]],
                              "hinge_axis_B": [round(x, 6) for x in s["hinge_axis"]]}
                 for k, s in zip(sorted(fin_map), surfs)},
        "part_map_STEP_to_B": mapping,
        "up_hint": P["up_hint"],
    }
    json.dump(frame, open(os.path.join(out, "frame.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    print(f"== {a.dart}: {len(tris)} 件 → {out}")
    print(f"axes {a.axes or P['axes']}  R det=+1  V={Vtot * 1e-9:.6f} m³  com_STEP_mm={[round(x, 3) for x in C_S]}")
    print(f"bbox_B lo={[round(x, 4) for x in lo]} hi={[round(x, 4) for x in hi]} extent={[round(x, 4) for x in ext]} (回读质心 {['%.1e' % x for x in Cw]})")
    for k in sorted(fin_map):
        s = surfs[k - 1]
        print(f"  fin_{k} ← {fin_map[k]}  hinge_pt_B={[round(x, 4) for x in s['hinge_line'][0]]} axis_B={[round(x, 3) for x in s['hinge_axis']]}"
              + (f"  anchor_B={[round(x, 4) for x in s['elastic']['anchor']]}" if "elastic" in s else ""))
    print(f"  薄壁件 (t_eff<{a.thin_mm}mm → FIN_LEVEL): " + (", ".join(f"{n}({t:.2f}mm)" for n, t in thin) or "无"))
    print("  逐件 t_eff: " + "  ".join(f"{n}={2 * pr[n][0] / pr[n][2]:.2f}" for n in tris))
    return 0


if __name__ == "__main__":
    sys.exit(main())
