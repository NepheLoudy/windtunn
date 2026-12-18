#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""STL 装配体几何质量属性 (体积加权质心, 均匀密度) — evt_180 修复 A

用法:
  python3 mass_props_stl.py <stl_dir> --unit mm [--out mass_properties_x.json]
                            [--mass-kg 0.16] [--exclude part_18,part_19]
                            [--dart sanjiao] [--note "..."]

输出 JSON 与 post_process.py --mass-props / MuJoCo 侧共用一份:
  com_B        : 质心, STL 坐标系 (= forces CofR 所在坐标系), 数值单位 = length_unit
  length_unit  : m | mm  — 与 CASEINFO.length_unit 必须一致 (post_process 单位守卫)
  volume       : 材料体积 (length_unit^3), 各件有向体积求和 (装配穿插件重复计)
  bbox         : [xmin,ymin,zmin,xmax,ymax,zmax]
  parts        : 逐件 {volume, centroid, bbox}
仅依赖标准库。质心为「均匀密度几何代理」— 真实质心以实机称重/支点法为准 (_status)。
"""
import argparse
import json
import math
import os
import struct
import sys


def read_stl(path):
    """返回 [(v0,v1,v2)] — 兼容二进制与 ASCII。"""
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


def part_props(tris):
    """有向体积 + 体积加权质心 + bbox (散度定理, 闭合网格成立)。"""
    vol6 = 0.0
    cx = cy = cz = 0.0
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    bad = 0
    for a, b, c in tris:
        for p in (a, b, c):
            for j in range(3):
                lo[j] = min(lo[j], p[j])
                hi[j] = max(hi[j], p[j])
        d6 = (a[0] * (b[1] * c[2] - b[2] * c[1])
              - a[1] * (b[0] * c[2] - b[2] * c[0])
              + a[2] * (b[0] * c[1] - b[1] * c[0]))
        if not math.isfinite(d6):
            bad += 1
            continue
        vol6 += d6
        cx += (a[0] + b[0] + c[0]) * d6
        cy += (a[1] + b[1] + c[1]) * d6
        cz += (a[2] + b[2] + c[2]) * d6
    V = vol6 / 6.0
    # 质心公式对绕序不变: vol6 与 cx/cy/cz 同号, 直接除即得真质心 (2026-12-19 verifier 修正:
    # 旧式乘 sgn 会把内向绕序件的质心翻负)
    cen = [cx / (4.0 * vol6), cy / (4.0 * vol6), cz / (4.0 * vol6)] if vol6 else [0.0] * 3
    V = abs(V)
    return V, cen, lo + hi, bad, len(tris)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stl_dir")
    ap.add_argument("--unit", required=True, choices=("m", "mm"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--dart", default="")
    ap.add_argument("--mass-kg", type=float, default=None, help="给了就出绕质心惯量 (kg·m²)")
    ap.add_argument("--exclude", default="", help="逗号分隔的件名 (不含 .stl)")
    ap.add_argument("--note", default="")
    args = ap.parse_args()

    ex = {s.strip() for s in args.exclude.split(",") if s.strip()}
    files = sorted(f for f in os.listdir(args.stl_dir) if f.lower().endswith(".stl") and f[:-4] not in ex)
    if not files:
        raise SystemExit(f"{args.stl_dir} 下没有 STL")

    parts, Vsum = {}, 0.0
    C = [0.0] * 3
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    for f in files:
        V, cen, bb, bad, n = part_props(read_stl(os.path.join(args.stl_dir, f)))
        parts[f[:-4]] = dict(volume=V, centroid=[round(x, 6) for x in cen],
                             bbox=[round(x, 4) for x in bb], tris=n, nonfinite_tris=bad)
        Vsum += V
        for j in range(3):
            C[j] += cen[j] * V
            lo[j] = min(lo[j], bb[j])
            hi[j] = max(hi[j], bb[3 + j])
    if Vsum <= 0:
        raise SystemExit("总体积 <= 0 — STL 法向/闭合性有问题")
    C = [x / Vsum for x in C]
    ext = [hi[j] - lo[j] for j in range(3)]

    out = {
        "_readme": "几何质量属性 (STL 体积加权, 均匀密度代理) — 质心坐标系 = STL/forces CofR 坐标系",
        "_convention": "com_B 与 CASEINFO.length_unit 同数值系; CofR 固定求解 + post_process 按本文件 com_B 平移力矩",
        "_geometry_origin": "STL 原点 = 装配原点 (≠ 质心)" if max(abs(x) for x in C) > 1e-9 * max(ext) else "STL 原点 = 质心",
        "_status": "GEOMETRIC_UNIFORM_DENSITY (2026-12-19 evt_180 修复A) — 真实质心以实机称重/支点法为准",
        "_method": "mass_props_stl.py 逐件有向体积求和 (装配穿插件重复计) + 体积加权质心",
        "dart": args.dart,
        "length_unit": args.unit,
        "volume": Vsum,
        "bbox": lo + hi,
        "extent": ext,
        "com_B": C,
        "parts": parts,
    }
    if args.note:
        out["_note"] = args.note
    if args.mass_kg:
        # 均匀密度: I 关于质心 (平行轴) — 单位 kg·m²
        k = args.mass_kg / Vsum
        s = 1.0 if args.unit == "m" else 1e-6          # length_unit^2 → m^2
        Ixx = Iyy = Izz = Ixy = Iyz = Izx = 0.0
        for f in files:
            for a, b, c in read_stl(os.path.join(args.stl_dir, f)):
                d6 = (a[0] * (b[1] * c[2] - b[2] * c[1])
                      - a[1] * (b[0] * c[2] - b[2] * c[0])
                      + a[2] * (b[0] * c[1] - b[1] * c[0]))
                x, y, z = (a[0] + b[0] + c[0]) / 4.0 - C[0], (a[1] + b[1] + c[1]) / 4.0 - C[1], (a[2] + b[2] + c[2]) / 4.0 - C[2]
                dm = k * abs(d6) / 6.0
                Ixx += dm * (y * y + z * z); Iyy += dm * (x * x + z * z); Izz += dm * (x * x + y * y)
                Ixy -= dm * x * y;      Iyz -= dm * y * z;      Izx -= dm * z * x
        out["mass_kg"] = args.mass_kg
        out["inertia_diag"] = [Ixx * s, Iyy * s, Izz * s]
        out["inertia_offdiag_m2"] = [Ixy * s, Iyz * s, Izx * s]
    txt = json.dumps(out, indent=1, ensure_ascii=False)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(txt + "\n")
    u = args.unit
    print(f"dart={args.dart or '-'} unit={u} parts={len(files)} volume={Vsum:.6g} {u}^3")
    print(f"bbox lo={[round(x, 3) for x in lo]} hi={[round(x, 3) for x in hi]} extent={[round(x, 3) for x in ext]}")
    print(f"com_B={[round(x, 4) for x in C]}")
    for name, p in parts.items():
        print(f"  {name:10s} V={p['volume']:12.4f} cen={p['centroid']} ext={[round(p['bbox'][j + 3] - p['bbox'][j], 2) for j in range(3)]}")
    if args.out:
        print(f"json -> {args.out}")


if __name__ == "__main__":
    main()
