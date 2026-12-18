#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""弹体扫气 case 后处理: 读 OpenFOAM forces → 风轴系数 → 追加 aero_table.csv

用法:
  python3 post_process.py <case_dir> [--tail 0.3] [--out .../aero_table.csv] [--json r.json]
                          [--mass-props mass_properties.json] [--cofr x,y,z]
  env: WT_FIN="d1,d2,d3,d4"  四舵独立角 (deg, 带舵工况必带 — 落 results.json + 表 de/da/dr 列)
       WT_TAG=<位形标签>      原样落 results.json.tag

坐标系: B 系 (x 前弹轴, y 右, z 下), 弹体固定、来流按 make_case.sh 约定。
来流方向 = -V̂_B; 升力方向 = 弹体系"上" (-z) 在垂直于来流平面内的分量。
力矩参考点: 求解 CofR (CASEINFO.CofR, 缺省原点); 真实质心经 --mass-props 的 com_B 平移:
    M_com = M_cofr + (cofr - com) × F
  (2026-12-19 evt_181 修符号: 原式写成 (com - cofr) × F, 与 M(c')=M(c)+(c-c')×F 相反 —
   模块3补测设计 预检闸②。v1 的 com 占位 [0,0,0] 与 CofR 重合, 历史表数值不受影响。)
单位守卫 (evt_180/181): 质心文件 length_unit 必须与 case 几何单位 (CASEINFO.length_unit,
  缺键按 L_ref 量级推断) 一致; |com - CofR| 不得超过 3·L_ref — 两道闸都拒绝出表, 不静默兜底。
依赖: 仅 Python 标准库。
"""
import argparse
import json
import math
import os
import re
import sys

TRIPLE = re.compile(r"\(([-\d.eE+]+)\s+([-\d.eE+]+)\s+([-\d.eE+]+)\)")


def parse_forces(path):
    """返回 [(t, F[3], M[3])] — pressure+viscous(+porous) 各分量求和。"""
    out = []
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            tri = TRIPLE.findall(s)
            if len(tri) not in (4, 6):
                continue
            v = [[float(x) for x in t] for t in tri]
            h = len(tri) // 2                       # 每组分量数: 4=pressure+viscous, 6=+porous
            F = [sum(v[i][j] for i in range(h)) for j in range(3)]
            M = [sum(v[i][j] for i in range(h, 2 * h)) for j in range(3)]
            out.append((float(s.split()[0]), F, M))
    return out


def collect(case):
    pats = [os.path.join(case, "postProcessing", "forces", "0", "forces.dat")]
    pats += [os.path.join(case, f"processor{i}", "postProcessing", "forces", "0", "forces.dat")
             for i in range(64)]
    files = [p for p in pats if os.path.exists(p)]
    if not files:
        raise FileNotFoundError("未找到 forces.dat (检查 controlDict functions.forces)")
    data = {}
    for fp in files:
        for t, F, M in parse_forces(fp):
            if t not in data:
                data[t] = ([0.0] * 3, [0.0] * 3)
            for j in range(3):
                data[t][0][j] += F[j]
                data[t][1][j] += M[j]
    ts = sorted(data)
    return ts, [data[t][0] for t in ts], [data[t][1] for t in ts]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0]]


def wind_axes(alpha_deg, beta_deg):
    a, b = math.radians(alpha_deg), math.radians(beta_deg)
    vhat = [math.cos(a) * math.cos(b), math.sin(b), math.sin(a) * math.cos(b)]
    drag = [-x for x in vhat]
    up0 = [0.0, 0.0, -1.0]
    c = dot(up0, drag)
    lift = [up0[i] - c * drag[i] for i in range(3)]
    nl = math.sqrt(dot(lift, lift))
    lift = [x / nl for x in lift]
    side = [lift[1] * drag[2] - lift[2] * drag[1],
            lift[2] * drag[0] - lift[0] * drag[2],
            lift[0] * drag[1] - lift[1] * drag[0]]
    ns = math.sqrt(dot(side, side))
    side = [x / ns for x in side]
    return drag, lift, side


def x_layout_mix(fin):
    """X 布局四舵独立角 → 通道分解 {de, da, dr, dn} (evt_179 单舵实测口径, evt_181 落码)。

    fin_k 象限编号: 1=(+y,+z) 2=(+y,-z) 3=(-y,-z) 4=(-y,+z); 正角 = 绕外径向铰链轴右手正转。
    四个基向量两两正交 (分量 ±1):
        纯俯仰 p=(+,+,-,-)   纯偏航 y=(+,-,-,+)   纯滚转 r=(+,+,+,+)   零位 n=(+,-,+,-)
    δ_k = de·p_k + da·r_k + dr·y_k + dn·n_k  ⇒  各通道 = δ 与对应基向量的内积 / 4。
    dn≠0 的位形在 X 布局下近似气动零位 (实测 Cm/Cn/Cl 全 <0.012), 出现即告警。
    """
    f1, f2, f3, f4 = [float(x) for x in fin]
    return {"de": (f1 + f2 - f3 - f4) / 4.0,
            "da": (f1 + f2 + f3 + f4) / 4.0,
            "dr": (f1 - f2 - f3 + f4) / 4.0,
            "dn": (f1 - f2 + f3 - f4) / 4.0}


def shift_moment(M, F, cofr, com):
    """力矩参考点平移: M_com = M_cofr + (cofr - com) × F。"""
    return [M[k] + cross(cofr, F)[k] - cross(com, F)[k] for k in range(3)]


def parse_cofr(text):
    """CASEINFO.CofR 文本 → [x,y,z]; 接受 '0' / '(x y z)' / 'x y z' / 'x,y,z'。单值 = 旧格式 (x 0 0)。"""
    toks = [t for t in re.split(r"[(),\s]+", text.strip()) if t]
    v = [float(t) for t in toks]
    if len(v) == 1:
        return [v[0], 0.0, 0.0]
    if len(v) != 3:
        raise RuntimeError(f"CASEINFO CofR 无法解析: {text!r}")
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("--tail", type=float, default=0.3, help="末段比例做时均")
    ap.add_argument("--out", default=None, help="aero_table.csv (append)")
    ap.add_argument("--json", default=None)
    ap.add_argument("--mass-props", default=None,
                    help="mass_properties.json — 真实质心 com_B; 力矩从求解 CofR 平移到该质心")
    ap.add_argument("--cofr", default=None, help="求解时 forces 的 CofR x,y,z (缺省读 CASEINFO.CofR)")
    args = ap.parse_args()

    case = os.path.abspath(args.case)
    info = {}
    with open(os.path.join(case, "CASEINFO"), encoding="utf-8") as f:
        for line in f:
            if "=" in line:
                k, v = line.strip().split("=", 1)
                info[k] = v
    V = float(info["V"]); alpha = float(info["alpha"]); beta = float(info["beta"])
    # 参考口径是系数定义的一部分: 缺键必须报错拒绝出表, 禁止静默退回旧占位口径
    # (S=pi/4*0.15^2, L=0.15 已废弃, 会让系数系统性脱钩 ~1.71x 且无人察觉)。
    missing_ref = [k for k in ("S_ref", "L_ref") if k not in info]
    if missing_ref:
        raise RuntimeError(
            "CASEINFO 缺参考口径键: %s — 系数口径不明确, 拒绝出表。"
            "请在该 case 的 CASEINFO 补写 S_ref=<参考面积> 与 L_ref=<参考长度> (与几何同单位;"
            "交付口径: 包围盒横向最大尺寸 d 的外接圆, S_ref=pi/4*d^2, L_ref=d; make_case.sh 自动写入)"
            % ", ".join(missing_ref))
    S = float(info["S_ref"])
    L = float(info["L_ref"])
    rho = float(info.get("rho", 1.225))

    # 几何长度单位: CASEINFO.length_unit (make_case 2026-12-19 起写入); 旧 case 缺键按 L_ref 量级推断
    # (镖体横向尺寸 0.1~0.3 m: L_ref>=1 只可能是 mm 数值系)
    unit = info.get("length_unit", "").strip() or ("mm" if L >= 1.0 else "m")
    if unit not in ("m", "mm"):
        raise RuntimeError(f"CASEINFO length_unit={unit!r} 不认识 (只认 m / mm)")

    # 力矩参考点: 求解 CofR (CASEINFO) → 参数化真实质心 (mass_properties.com_B), M_com = M_cofr + (cofr-com)×F
    cofr = parse_cofr(args.cofr.replace(",", " ")) if args.cofr else parse_cofr(info.get("CofR", "0"))
    com = list(cofr)
    com_src = "solve-cofr (未给 --mass-props, 力矩即绕求解 CofR)"
    if args.mass_props:
        mp = json.load(open(args.mass_props, encoding="utf-8"))
        mp_unit = mp.get("length_unit", "")
        if mp_unit != unit:
            raise RuntimeError(
                "单位守卫: 质心文件 %s 的 length_unit=%r 与 case 几何单位 %r 不一致 — 拒绝出表。"
                "质心与 CofR 必须同数值系 (evt_180: 装配原点≠质心 + 单位错位会把阻力臂全部计成力矩)。"
                % (args.mass_props, mp_unit or "<缺键>", unit))
        com = [float(x) for x in mp["com_B"]]
        com_src = f"{args.mass_props} (status={mp.get('_status', '?')[:40]})"
    dmax = max(abs(com[k] - cofr[k]) for k in range(3))
    if dmax > 3.0 * L:
        raise RuntimeError(
            "参考点守卫: |com - CofR|max=%.4g 超过 3·L_ref=%.4g (%s) — 质心落在几何尺度之外, "
            "大概率单位/坐标系错位, 拒绝出表。" % (dmax, 3.0 * L, unit))
    qS = 0.5 * rho * V * V * S

    # 四舵独立角 (带舵工况由 run_pack 透传 WT_FIN)
    fin = [float(x) for x in os.environ.get("WT_FIN", "").split(",") if x.strip()] if os.environ.get("WT_FIN") else None
    tag = os.environ.get("WT_TAG") or None
    if fin is not None and len(fin) != 4:
        raise RuntimeError(f"WT_FIN={os.environ.get('WT_FIN')!r} 必须是 4 个舵角")
    mix = x_layout_mix(fin) if fin else {"de": 0.0, "da": 0.0, "dr": 0.0, "dn": 0.0}

    ts, F, M = collect(case)
    n0 = int(len(ts) * (1.0 - args.tail))
    n = len(ts) - n0
    if n < 1:
        raise RuntimeError(f"forces.dat 采样不足 ({len(ts)} 行), 无法做末段时均")
    Fm = [sum(F[i][j] for i in range(n0, len(ts))) / n for j in range(3)]
    Mm = [sum(M[i][j] for i in range(n0, len(ts))) / n for j in range(3)]
    fmax = max(abs(x) for x in Fm) or 1e-9
    Fres = max(math.sqrt(sum((F[i][j] - Fm[j]) ** 2 for j in range(3)))
               for i in range(n0, len(ts))) / fmax

    drag, lift, side = wind_axes(alpha, beta)
    Mm = shift_moment(Mm, Fm, cofr, com)
    CD = dot(Fm, drag) / qS
    CL = dot(Fm, lift) / qS
    CY = dot(Fm, side) / qS
    Cm = Mm[1] / (qS * L)
    Cl = Mm[0] / (qS * L)
    Cn = Mm[2] / (qS * L)

    print(f"case   : {case}")
    print(f"V={V} alpha={alpha} beta={beta}  samples={len(ts)} (avg last {n})  unit={unit}")
    if fin:
        print(f"fin    : {fin}  → de={mix['de']:+.3f} da={mix['da']:+.3f} dr={mix['dr']:+.3f}"
              f"{'  (dn=%+.3f 零位通道≠0!)' % mix['dn'] if abs(mix['dn']) > 1e-9 else ''}"
              f"{'  tag=' + tag if tag else ''}")
    print(f"力矩参考点: {com_src}  com_B={com}")
    print(f"F_B    : [{Fm[0]:+.4f} {Fm[1]:+.4f} {Fm[2]:+.4f}]")
    print(f"M_B    : [{Mm[0]:+.5f} {Mm[1]:+.5f} {Mm[2]:+.5f}]")
    print(f"CL={CL:+.5f}  CD={CD:+.5f}  Cm={Cm:+.5f}  CY={CY:+.5f}  Cl={Cl:+.5f}  Cn={Cn:+.5f}")
    print(f"末段力振荡 (max|F-Fmean|/max|Fmean|) = {Fres:.3f}"
          f"  {'<-- 疑似未收敛' if Fres > 0.05 else '(收敛可接受)'}")
    if fin and abs(mix["dn"]) > 1e-9:
        print("WARN: 零位通道 dn≠0 (X 布局下近似气动零位) — 检查舵角向量", file=sys.stderr)
    if alpha > 0.5 and CL <= 0:
        print("WARN: alpha>0 但 CL<=0 — 来流/攻角符号约定需复核", file=sys.stderr)
    if CD <= 0:
        print("WARN: CD<=0 — 阻力方向或力符号异常", file=sys.stderr)

    row = dict(V=V, alpha=alpha, beta=beta, de=mix["de"], da=mix["da"], dr=mix["dr"],
               CL=CL, CD=CD, Cm=Cm, CY=CY, Cl=Cl, Cn=Cn)
    if args.json:
        out = {"coeffs": row, "F_B": Fm, "M_B": Mm,
               "M_B_at_cofr": [sum(M[i][j] for i in range(n0, len(ts))) / n for j in range(3)],
               "moment_ref": com, "moment_ref_src": com_src, "cofr_solve": cofr,
               "length_unit": unit, "S_ref": S, "L_ref": L, "rho": rho,
               "residual_rel": Fres, "converged": Fres <= 0.05, "n_samples": n}
        if fin:
            out["fin"] = fin
            out["mix"] = mix
        if tag:
            out["tag"] = tag
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2)
        print(f"json -> {args.json}")
    if args.out:
        new = not os.path.exists(args.out)
        with open(args.out, "a", encoding="utf-8") as f:
            if new:
                # 表头写 CASEINFO 实际值 (10-30 拟真性审查: 硬编码占位值曾让 lookup_aero
                # 元数据与行内系数脱钩 — lookup_aero 消费 S_REF, 差 1.71x)。
                # MOMENT_REF = 本次 M_B 实际参考点 (recompute_cm.py 消费此字段)
                # (表头键集不增: merge_master 按表头元数据一致性拒合 — 单位等信息走 results.json)
                f.write("# S_REF=%.12g L_REF=%.12g RHO=%.12g MOMENT_REF=%s\n"
                        % (S, L, rho, ",".join("%.6g" % x for x in com)))
                f.write("V,alpha,beta,de,da,dr,CL,CD,Cm,CY,Cl,Cn\n")
            # 带舵行的 de/da/dr = X 布局通道分解 (x_layout_mix); 零舵行恒 0 — 与历史表逐字节一致
            f.write("%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f\n"
                    % (V, alpha, beta, mix["de"], mix["da"], mix["dr"], CL, CD, Cm, CY, Cl, Cn))
        print(f"appended -> {args.out}")


if __name__ == "__main__":
    main()
