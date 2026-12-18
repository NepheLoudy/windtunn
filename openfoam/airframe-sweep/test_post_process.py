#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""post_process / recompute_cm 力矩平移与单位守卫回归 (2026-12-19 evt_181)

    py -3 test_post_process.py        (仅标准库 unittest, 不需要 OpenFOAM)

覆盖:
  1. 力矩平移符号: M(c') = M(c) + (c − c')×F — 手算例逐位对拍 (原实现符号反, 模块3 预检闸②)
  2. round-trip: 先后平移到两点再回原点 = 原力矩
  3. X 布局通道分解: 四个基向量各出唯一通道; 任意 δ 与 (de,da,dr,dn) 互逆
  4. 单位守卫 / 参考点守卫 / WT_FIN 形状: 该拒的拒, 该过的过 (临时 case 目录 + 合成 forces.dat)
  5. CASEINFO.CofR 解析 (旧格式 '0' / 新格式 '(x y z)')
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from post_process import cross, shift_moment, x_layout_mix, parse_cofr  # noqa: E402

PP = os.path.join(HERE, "post_process.py")


class TestShift(unittest.TestCase):
    def test_hand_example(self):
        # 力 F=(0,1,0) 作用在 x=(0,0,1): 绕原点 M0 = x×F = (-1,0,0); 绕作用点 Q=(0,0,1) 应为 0
        F, x, Q = [0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [0.0, 0.0, 1.0]
        M0 = cross(x, F)
        self.assertAlmostEqual(M0[0], -1.0)
        MQ = shift_moment(M0, F, [0.0, 0.0, 0.0], Q)
        for v in MQ:
            self.assertAlmostEqual(v, 0.0, places=12)
        # 再反例: 平移到 P=(1,0,0) → M = (x−P)×F = (−1,0,1)×(0,1,0) = (-1,0,-1)
        MP = cross([x[0] - 1.0, x[1], x[2]], F)          # x − P, P=(1,0,0)
        got = shift_moment(M0, F, [0.0, 0.0, 0.0], [1.0, 0.0, 0.0])
        for a, b in zip(got, MP):
            self.assertAlmostEqual(a, b, places=12)

    def test_roundtrip(self):
        M, F = [0.3, -1.2, 2.5], [10.0, -4.0, 0.7]
        a, b, c = [0.01, -0.02, 0.03], [0.1, 0.2, -0.3], [-0.05, 0.0, 0.07]
        m = shift_moment(M, F, a, b)
        m = shift_moment(m, F, b, c)
        m = shift_moment(m, F, c, a)
        for u, v in zip(m, M):
            self.assertAlmostEqual(u, v, places=9)


class TestXMix(unittest.TestCase):
    def test_basis(self):
        p, y, r, n = [1, 1, -1, -1], [1, -1, -1, 1], [1, 1, 1, 1], [1, -1, 1, -1]
        m = x_layout_mix(p)
        self.assertEqual((m["de"], m["da"], m["dr"], m["dn"]), (1.0, 0.0, 0.0, 0.0))
        m = x_layout_mix(r)
        self.assertEqual((m["de"], m["da"], m["dr"], m["dn"]), (0.0, 1.0, 0.0, 0.0))
        m = x_layout_mix(y)
        self.assertEqual((m["de"], m["da"], m["dr"], m["dn"]), (0.0, 0.0, 1.0, 0.0))
        m = x_layout_mix(n)
        self.assertEqual((m["de"], m["da"], m["dr"], m["dn"]), (0.0, 0.0, 0.0, 1.0))

    def test_inverse(self):
        fin = [10.0, -4.0, 7.5, -20.0]
        m = x_layout_mix(fin)
        back = [m["de"] * p + m["da"] * r + m["dr"] * y + m["dn"] * n
                for p, r, y, n in zip([1, 1, -1, -1], [1, 1, 1, 1], [1, -1, -1, 1], [1, -1, 1, -1])]
        for a, b in zip(back, fin):
            self.assertAlmostEqual(a, b, places=9)


def _case(tmp, cofr_line="CofR=0", unit_line=None, S=0.0103, L=0.1146):
    os.makedirs(os.path.join(tmp, "postProcessing", "forces", "0"), exist_ok=True)
    with open(os.path.join(tmp, "CASEINFO"), "w", encoding="utf-8") as f:
        f.write(f"V=13\nalpha=0.0\nbeta=0.0\nrho=1.225\nS_ref={S}\nL_ref={L}\n{cofr_line}\n")
        if unit_line:
            f.write(unit_line + "\n")
    qS = 0.5 * 1.225 * 13.0 ** 2 * S
    with open(os.path.join(tmp, "postProcessing", "forces", "0", "forces.dat"), "w", encoding="utf-8") as f:
        f.write("# forces\n")
        for i in range(20):     # 恒定: F=(−qS·CD, 0, −qS·CL), M=0 (关于 CofR)
            # OpenFOAM forces 格式: t ((Fp) (Fv)) ((Mp) (Mv)) — 压差/粘性各担一半
            f.write("%d\t((%.6e 0 0) (%.6e 0 0)) ((0 0 0) (0 0 0))\n" % (i, -qS * 0.1, -qS * 0.1))
            f.write("%d\t((0 0 %.6e) (0 0 %.6e)) ((0 0 0) (0 0 0))\n" % (i, -qS * 0.05, -qS * 0.05))


def _run(case, *extra, env=None):
    e = dict(os.environ)
    e.pop("WT_FIN", None)
    e.update(env or {})
    return subprocess.run([sys.executable, PP, case] + list(extra), capture_output=True, text=True, env=e)


def _mp(path, com, unit=None, with_unit=True):
    d = {"com_B": com}
    if with_unit:
        d["length_unit"] = unit
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f)
    return path


class TestGuards(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pp_test_")
        self.case = os.path.join(self.tmp, "case")
        _case(self.case)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _coeffs(self, r):
        with open(os.path.join(self.tmp, "r.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_v1_like_passthrough(self):
        mp = _mp(os.path.join(self.tmp, "mp_m.json"), [0, 0, 0], "m")
        r = _run(self.case, "--mass-props", mp, "--json", os.path.join(self.tmp, "r.json"))
        self.assertEqual(r.returncode, 0, r.stderr)
        j = self._coeffs(r)
        self.assertAlmostEqual(j["coeffs"]["CD"], 0.2, places=6)
        self.assertAlmostEqual(j["coeffs"]["CL"], 0.1, places=6)
        self.assertEqual(j["length_unit"], "m")

    def test_unit_mismatch_rejected(self):
        mp = _mp(os.path.join(self.tmp, "mp_mm.json"), [80.0, 0, 0], "mm")
        r = _run(self.case, "--mass-props", mp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("单位守卫", r.stderr)

    def test_missing_unit_rejected(self):
        mp = _mp(os.path.join(self.tmp, "mp_nounit.json"), [0, 0, 0], with_unit=False)
        r = _run(self.case, "--mass-props", mp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("单位守卫", r.stderr)

    def test_reference_distance_rejected(self):
        mp = _mp(os.path.join(self.tmp, "mp_far.json"), [5.0, 0, 0], "m")   # 5 m >> 3·L_ref
        r = _run(self.case, "--mass-props", mp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("参考点守卫", r.stderr)

    def test_mm_case_with_mm_com(self):
        c2 = os.path.join(self.tmp, "case_mm")
        _case(c2, S=37671.9, L=219.0, unit_line="length_unit=mm")
        mp = _mp(os.path.join(self.tmp, "mp_mm.json"), [0.22, 80.23, -0.62], "mm")
        r = _run(c2, "--mass-props", mp, "--json", os.path.join(self.tmp, "r.json"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertAlmostEqual(self._coeffs(r)["coeffs"]["CD"], 0.2, places=6)

    def test_unit_inferred_from_lref_when_key_missing(self):
        c2 = os.path.join(self.tmp, "case_mm")
        _case(c2, S=37671.9, L=219.0)
        mp = _mp(os.path.join(self.tmp, "mp_mm.json"), [0.22, 80.23, -0.62], "mm")
        r = _run(c2, "--mass-props", mp, "--json", os.path.join(self.tmp, "r.json"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self._coeffs(r)["length_unit"], "mm")

    def test_fin_env_and_mix_columns(self):
        out = os.path.join(self.tmp, "t.csv")
        r = _run(self.case, "--out", out, env={"WT_FIN": "10,10,-10,-10", "WT_TAG": "pp"})
        self.assertEqual(r.returncode, 0, r.stderr)
        row = open(out, encoding="utf-8").read().strip().splitlines()[-1].split(",")
        self.assertEqual([float(x) for x in row[3:6]], [10.0, 0.0, 0.0])
        r = _run(self.case, env={"WT_FIN": "10,-10,-10,10"})
        self.assertEqual(r.returncode, 0, r.stderr)
        r = _run(self.case, env={"WT_FIN": "10,10"})
        self.assertNotEqual(r.returncode, 0)

    def test_cofr_parse(self):
        self.assertEqual(parse_cofr("0"), [0.0, 0.0, 0.0])
        self.assertEqual(parse_cofr("(0.01 -0.02 0.3)"), [0.01, -0.02, 0.3])
        self.assertEqual(parse_cofr("0.5,0,0"), [0.5, 0.0, 0.0])
        with self.assertRaises(RuntimeError):
            parse_cofr("(1 2)")


if __name__ == "__main__":
    unittest.main(verbosity=2)
