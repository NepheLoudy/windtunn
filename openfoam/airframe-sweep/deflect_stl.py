#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按舵偏角旋转操纵面 STL → 生成某个舵位形的 triSurface 几何组

用法:
  python3 deflect_stl.py <assembly.json> --de 5 --da 0 --dr 0 --out <triSurface_dir>      (面须带 mix 定义)
  python3 deflect_stl.py <assembly.json> --angles '{"fin_1": 5, "fin_2": 5, "fin_3": -5, "fin_4": -5}' --out ...

读 airframe_assembly.json: body.mesh (单件) 或 body.meshes (多件, 2026-12-19) + control_surfaces[].{mesh, hinge_line, mix, flip, range_deg, elastic}
绕铰链线 (A→B, 右手定则) 旋转各面, 输出 body STL + 各 fin STL (二进制) 到 triSurface 目录。
  - 面带 "elastic" 块 (三角翼帆板, evt_176/181): 不做刚体旋转, 走 helix 渐进旋转场
    (每顶点绕同一轴转 θ·w(d), w=smoothstep, 锚点邻域钉死) — 弹性根部拉伸模型。
  - 面无 mix 定义 (null/缺键) 时 --de/--da/--dr 直接报错 (2026-12-19: 旧代码 NoneType 崩/被改成
    {"de":1} 四舵同号 = evt_179 已证伪的滚转耦合位形)。四舵独立角一律走 --angles。

X 布局通道 ↔ 四舵独立角 (evt_179 实测, post_process.x_layout_mix 同口径):
  纯俯仰 [+,+,-,-]  纯偏航 [+,-,-,+]  纯滚转 [+,+,+,+]  零位 [+,-,+,-]   (fin_k 象限 1:(+y,+z) 2:(+y,-z) 3:(-y,-z) 4:(-y,+z))
依赖: 仅标准库。
"""
import argparse
import json
import math
import os
import shutil
import struct
import sys


def read_stl(path):
    """返回 (triangles[N][3][3]) — 兼容 ASCII 与二进制 STL。"""
    with open(path, "rb") as f:
        data = f.read()
    n = (len(data) - 84) // 50
    if len(data) >= 84 and 84 + 50 * n == len(data) and not data[:5].lower() == b"solid":
        tris = []
        off = 84
        for _ in range(n):
            vals = struct.unpack("<12fH", data[off:off + 50])
            v = vals[3:12]
            tris.append([(v[0], v[1], v[2]), (v[3], v[4], v[5]), (v[6], v[7], v[8])])
            off += 50
        return tris
    tris, cur = [], []
    for line in data.decode("utf-8", "ignore").splitlines():
        s = line.strip().split()
        if s and s[0] == "vertex":
            cur.append(tuple(float(x) for x in s[1:4]))
            if len(cur) == 3:
                tris.append(cur)
                cur = []
    if not tris:
        raise ValueError(f"{path}: 无法解析为 STL")
    return tris


def write_stl(path, tris):
    with open(path, "wb") as f:
        f.write(b"binary STL (deflect_stl.py)".ljust(80, b" "))
        f.write(struct.pack("<I", len(tris)))
        for tri in tris:
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
            ux, uy, uz = bx - ax, by - ay, bz - az
            vx, vy, vz = cx - ax, cy - ay, cz - az
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            f.write(struct.pack("<12fH", nx / ln, ny / ln, nz / ln,
                                ax, ay, az, bx, by, bz, cx, cy, cz, 0))


def rot_point(v, p0, axis, deg):
    th = math.radians(deg)
    c, s = math.cos(th), math.sin(th)
    kx, ky, kz = axis
    vx, vy, vz = v[0] - p0[0], v[1] - p0[1], v[2] - p0[2]
    dot = vx * kx + vy * ky + vz * kz
    return (p0[0] + vx * c + (ky * vz - kz * vy) * s + kx * dot * (1 - c),
            p0[1] + vy * c + (kz * vx - kx * vz) * s + ky * dot * (1 - c),
            p0[2] + vz * c + (kx * vy - ky * vx) * s + kz * dot * (1 - c))


def rotate(tris, p0, axis, deg):
    """绕经过 p0、方向 axis 的直线右手旋转 deg 度 (刚体)。"""
    out = []
    for tri in tris:
        out.append([rot_point(v, p0, axis, deg) for v in tri])
    return out


def helix(tris, p0, axis, deg, anchor, r0, r_far):
    """helix 渐进旋转形变场 (三角翼帆板弹性根部, evt_176 形变场 v2):

    每顶点绕同一铰链轴转 θ·w(d), d=|v−anchor|, w=smoothstep((d−r0)/(r_far−r0))。
    锚点邻域 (d<r0, 螺丝软固连孔) 钉死不动, 远场 (d≥r_far) 整角刚转, 中间带材料连续拉伸。
    纯旋转 ⇒ 局部体积守恒 (验证 dV≈+0.08% @15°); w 只是位置的函数 ⇒ 共享顶点映射一致, 网格保持闭合。
    """
    th = math.radians(deg)
    span = max(r_far - r0, 1e-12)
    out = []
    for tri in tris:
        nt = []
        for v in tri:
            d = math.sqrt((v[0] - anchor[0]) ** 2 + (v[1] - anchor[1]) ** 2 + (v[2] - anchor[2]) ** 2)
            t = min(1.0, max(0.0, (d - r0) / span))
            w = t * t * (3.0 - 2.0 * t)
            nt.append(rot_point(v, p0, axis, math.degrees(th * w)))
        out.append(nt)
    return out


def signed_volume(tris):
    v6 = 0.0
    for a, b, c in tris:
        v6 += (a[0] * (b[1] * c[2] - b[2] * c[1])
               - a[1] * (b[0] * c[2] - b[2] * c[0])
               + a[2] * (b[0] * c[1] - b[1] * c[0]))
    return abs(v6) / 6.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("assembly")
    ap.add_argument("--de", type=float, default=0.0)
    ap.add_argument("--da", type=float, default=0.0)
    ap.add_argument("--dr", type=float, default=0.0)
    ap.add_argument("--angles", default=None, help='直接指定各面角度 (deg), 如 {"fin_1": 5, "fin_3": -5}')
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    with open(args.assembly, encoding="utf-8") as f:
        asm = json.load(f)
    base = os.path.dirname(os.path.abspath(args.assembly))
    os.makedirs(args.out, exist_ok=True)

    direct = json.loads(args.angles) if args.angles else None
    cmd = {"de": args.de, "da": args.da, "dr": args.dr}

    def resolve(mesh):
        p = os.path.join(base, mesh)
        if os.path.exists(p):
            return p
        if os.path.exists(mesh):
            return os.path.abspath(mesh)
        raise FileNotFoundError(f"找不到网格 {mesh} (查过 {base}/ 与当前目录)")

    # 机身/其余件: 单件 body.mesh 或多件 body.meshes, 原样拷贝 (名字保持)
    body_meshes = asm["body"].get("meshes") or [asm["body"]["mesh"]]
    for bm in body_meshes:
        shutil.copyfile(resolve(bm), os.path.join(args.out, os.path.basename(bm)))
    print(f"body  -> {len(body_meshes)} 件原样拷贝 ({', '.join(os.path.basename(b) for b in body_meshes[:4])}{', ...' if len(body_meshes) > 4 else ''})")

    for surf in asm["control_surfaces"]:
        name = surf["name"]
        if direct is not None:
            ang = float(direct.get(name, 0.0))
        else:
            mix = surf.get("mix")
            if not mix:
                sys.exit(f"{name}: 无混控定义 (mix=null) — 不接受 --de/--da/--dr "
                         f"(四舵同号位形 evt_179 已证伪为滚转耦合); 请用 --angles 直传四舵独立角")
            ang = sum(float(mix.get(k, 0.0)) * cmd[k] for k in ("de", "da", "dr"))
        if surf.get("flip"):
            ang = -ang
        lo, hi = surf.get("range_deg", [-90, 90])
        if not (lo - 1e-9 <= ang <= hi + 1e-9):
            print(f"WARN: {name} 角度 {ang:.2f}° 超行程 [{lo},{hi}]，已限幅", file=sys.stderr)
            ang = max(lo, min(hi, ang))

        A, B = surf["hinge_line"]
        d = [B[i] - A[i] for i in range(3)]
        ln = math.sqrt(sum(x * x for x in d))
        if ln < 1e-9:
            raise ValueError(f"{name}: hinge_line 两点重合")
        axis = [x / ln for x in d]

        tris = read_stl(resolve(surf["mesh"]))
        if abs(ang) > 1e-12:
            v0 = signed_volume(tris)
            el = surf.get("elastic")
            if el:
                tris = helix(tris, A, axis, ang, el["anchor"], float(el.get("r0", 0.003)), float(el.get("r_far", 0.025)))
                dv = (signed_volume(tris) - v0) / v0 * 100.0
                print(f"{name:10s} elastic helix θ={ang:+.2f}° d={dv:+.3f}% tris={len(tris)}")
            else:
                tris = rotate(tris, A, axis, ang)
        fname = f"fin_{name}.stl" if not surf["mesh"].startswith("fin_") else surf["mesh"]
        write_stl(os.path.join(args.out, fname), tris)
        print(f"{name:10s} -> {fname}  angle={ang:+.2f}°  tris={len(tris)}")

    print(f"done -> {args.out}")


if __name__ == "__main__":
    main()
