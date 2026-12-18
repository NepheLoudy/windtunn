#!/usr/bin/env bash
# 生成一个弹体扫气工况 case (从 case_template 实例化)
#   usage: make_case.sh <V> <alpha_deg> [beta_deg] [dest_dir]
#   环境变量: GEOM_DIR=<含 *.stl 的目录>  (默认 <脚本目录>/geometry)
#             SURF_LEVEL=<壁面细化级>     (默认 4)
#             FIN_LEVEL=<舵面细化级>      (默认 = SURF_LEVEL)
#             BOX_LEVEL=<近体盒细化级>    (默认 3)
#             LAYERS=<边界层> (默认 0; SURF_LEVEL>=6 自动开 3 层 — T1 档)
#             I_TURB=<湍流入流强度>       (默认 0.02)
#   V: 来流速度 m/s; alpha/beta: 攻角/侧滑角 deg (B 系定义)
set -euo pipefail

V=${1:?usage: make_case.sh <V> <alpha_deg> [beta_deg] [dest_dir]}
ALPHA=${2:?usage: make_case.sh <V> <alpha_deg> [beta_deg] [dest_dir]}
BETA=${3:-0}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
DEST=${4:-"$(pwd)/case_V${V}_a${ALPHA}_b${BETA}"}
GEOM=${GEOM_DIR:-"$HERE/geometry"}
SURF_LEVEL=${SURF_LEVEL:-4}
FIN_LEVEL=${FIN_LEVEL:-$SURF_LEVEL}
BOX_LEVEL=${BOX_LEVEL:-3}

RHO=1.225
I_TURB=${I_TURB:-0.02}

[ -d "$GEOM" ] || { echo "GEOM_DIR 不存在: $GEOM"; exit 1; }
STLS=$(cd "$GEOM" && ls *.stl 2>/dev/null || true)
[ -n "$STLS" ] || { echo "$GEOM 下没有 .stl"; exit 1; }

# ---- 几何包围盒 (m) ----
read -r X0 Y0 Z0 X1 Y1 Z1 <<<"$(cd "$GEOM" && python3 - <<'PY'
import struct, glob, os
lo=[1e9]*3; hi=[-1e9]*3
for f in glob.glob('*.stl'):
    d=open(f,'rb').read()
    if d[:5].lower()==b'solid' and b'facet' in d[:400]:
        vs=[l.split()[1:4] for l in d.decode('utf-8','ignore').splitlines() if l.strip().startswith('vertex')]
        pts=[tuple(float(x) for x in v) for v in vs]
    else:
        n=struct.unpack('<I',d[80:84])[0]; pts=[]
        for i in range(n):
            v=struct.unpack('<12fH', d[84+i*50:84+i*50+50])[3:12]
            pts += [v[0:3], v[3:6], v[6:9]]
    for p in pts:
        for j in range(3):
            lo[j]=min(lo[j],p[j]); hi[j]=max(hi[j],p[j])
print(' '.join('%.6f'%v for v in lo+hi))
PY
)"

L=$(awk -v a="$X0" -v b="$X1" 'BEGIN{printf "%.6f", b-a}')
if [ -z "$L" ] || [ "$(awk -v l="$L" 'BEGIN{print (l<=0)?1:0}')" = "1" ]; then echo "包围盒异常"; exit 1; fi

# 弹轴守卫 (2026-12-19 evt_181 新镖 smoke 侧向来流事故): 本脚本来流恒沿 -x (飞行方向 = +x),
# 包围盒最长维必须是 x。三角翼弹轴 Z / 龙骨弹轴 Y 直接喂进来 = 来流垂直弹轴 — 拒绝建 case;
# 要先 normalize_dart.py 归一到 B 系。故意侧吹试验显式 WT_ALLOW_OFFAXIS=1。
EX=$(awk -v a="$X0" -v b="$X1" 'BEGIN{print b-a}')
EY=$(awk -v a="$Y0" -v b="$Y1" 'BEGIN{print b-a}')
EZ=$(awk -v a="$Z0" -v b="$Z1" 'BEGIN{print b-a}')
if [ -z "${WT_ALLOW_OFFAXIS:-}" ] && awk -v x="$EX" -v y="$EY" -v z="$EZ" 'BEGIN{exit !(x < (y>z?y:z) - 1e-9)}'; then
  echo "弹轴守卫: 包围盒 x 向 ($EX) 不是最长维 (y=$EY z=$EZ) — 来流将垂直于弹轴, 拒绝建 case。"
  echo "  正解 = 先 normalize_dart.py 把几何归一到 B 系 (x 前弹轴, 米制, 原点=质心); 故意侧吹用 WT_ALLOW_OFFAXIS=1"
  exit 1
fi
# 几何长度单位 (post_process 单位守卫消费): 与 post_process 同判据 = 参考长度 L_ref (横向尺寸) 量级,
# 不用 x-extent (长细比大的米制弹 x=1.5m 会被误判成 mm — 2026-12-19 verifier 修正)
SREF=$(awk -v y0="$Y0" -v y1="$Y1" -v z0="$Z0" -v z1="$Z1" 'BEGIN{
  dy=y1-y0; dz=z1-z0; d=(dy>dz)?dy:dz; printf "%.9f", 3.141592653589793/4*d*d}')
LREF=$(awk -v y0="$Y0" -v y1="$Y1" -v z0="$Z0" -v z1="$Z1" 'BEGIN{
  dy=y1-y0; dz=z1-z0; d=(dy>dz)?dy:dz; printf "%.4f", d}')
if [ -n "${GEOM_UNIT:-}" ]; then UNIT=$GEOM_UNIT
elif awk -v l="$LREF" 'BEGIN{exit !(l>=1)}'; then UNIT=mm; else UNIT=m; fi
# 力矩参考点 CofR (STL 坐标系, 与几何同单位): 缺省原点 (几何按质心为原点导出时即质心); WT_COFR="x y z" 可指定
COFRX=0; COFRY=0; COFRZ=0
if [ -n "${WT_COFR:-}" ]; then
  set -- $WT_COFR
  if [ "$#" -ne 3 ]; then echo "WT_COFR 需恰好 3 个数 (x y z): '$WT_COFR'"; exit 1; fi
  COFRX=$1; COFRY=$2; COFRZ=$3
  for v in "$COFRX" "$COFRY" "$COFRZ"; do
    case "$v" in *[!0-9.eE+-]*|"") echo "WT_COFR 分量非法: '$v'"; exit 1;; esac
  done
fi

# 域: 上游 3L / 下游 6L / 侧向 3L
XU=$(awk -v x="$X1" -v l="$L" 'BEGIN{printf "%.4f", x+3*l}')
XL=$(awk -v x="$X0" -v l="$L" 'BEGIN{printf "%.4f", x-6*l}')
DY=$(awk -v a="$Y0" -v b="$Y1" -v l="$L" 'BEGIN{printf "%.4f", (b-a)/2+3*l}')
DZ=$(awk -v a="$Z0" -v b="$Z1" -v l="$L" 'BEGIN{printf "%.4f", (b-a)/2+3*l}')
CYM=$(awk -v a="$Y0" -v b="$Y1" 'BEGIN{printf "%.4f", (a+b)/2}')
CZM=$(awk -v a="$Z0" -v b="$Z1" 'BEGIN{printf "%.4f", (a+b)/2}')
Y0D=$(awk -v c="$CYM" -v d="$DY" 'BEGIN{printf "%.4f", c-d}')
Y1D=$(awk -v c="$CYM" -v d="$DY" 'BEGIN{printf "%.4f", c+d}')
# 试验 A (evt_169): WT_YSHIFT=<米> 时 Y 域整体平移 (背景网格相对镖体横移, 几何不动) — 网格源裁决用
if [ -n "${WT_YSHIFT:-}" ]; then
  Y0D=$(awk -v y="$Y0D" -v s="$WT_YSHIFT" 'BEGIN{printf "%.4f", y+s}')
  Y1D=$(awk -v y="$Y1D" -v s="$WT_YSHIFT" 'BEGIN{printf "%.4f", y+s}')
  echo "  [试验A] Y 域平移 +${WT_YSHIFT} m"
fi
Z0D=$(awk -v c="$CZM" -v d="$DZ" 'BEGIN{printf "%.4f", c-d}')
Z1D=$(awk -v c="$CZM" -v d="$DZ" 'BEGIN{printf "%.4f", c+d}')
# 基础网格: 弦长方向每 4 格一个弹长
NX=$(awk -v l="$L" -v xl="$XL" -v xu="$XU" 'BEGIN{printf "%d", int((xu-xl)/(l/4)+0.5)}')
NY=$(awk -v y0="$Y0D" -v y1="$Y1D" -v l="$L" 'BEGIN{printf "%d", int((y1-y0)/(l/4)+0.5)}')
NZ=$(awk -v z0="$Z0D" -v z1="$Z1D" -v l="$L" 'BEGIN{printf "%d", int((z1-z0)/(l/4)+0.5)}')

# 近体细化盒: 包围盒外扩 0.6L (避开壁面), 用它在 snappy 里做 level=BOX_LEVEL
BX0=$(awk -v x="$X0" -v l="$L" 'BEGIN{printf "%.4f", x-0.6*l}')
BX1=$(awk -v x="$X1" -v l="$L" 'BEGIN{printf "%.4f", x+0.6*l}')
BY0=$(awk -v c="$CYM" -v l="$L" -v d="$DY" 'BEGIN{printf "%.4f", c-(d<0.9*l?d:0.9*l)}')
BY1=$(awk -v c="$CYM" -v l="$L" -v d="$DY" 'BEGIN{printf "%.4f", c+(d<0.9*l?d:0.9*l)}')
BZ0=$(awk -v c="$CZM" -v l="$L" -v d="$DZ" 'BEGIN{printf "%.4f", c-(d<0.9*l?d:0.9*l)}')
BZ1=$(awk -v c="$CZM" -v l="$L" -v d="$DZ" 'BEGIN{printf "%.4f", c+(d<0.9*l?d:0.9*l)}')
# 流体内点 (snappy locationInMesh): bbox 鼻端再往上游 1.5L 的轴线上 — 上游自由流区, 任意弹长都安全
# (2026-12-18/19 两修: 旧公式 "bbox 中心 -x 0.35L" 假定弹轴=X 且点贴近鼻尖, 弹轴不沿 X 时点落几何内 →
#  snappy 保留多个不连通区 → p 奇异 FPE。域上游段长 3L, 取其中点。)
Px=$(awk -v a="$X0" -v l="$L" 'BEGIN{printf "%.4f", a-1.5*l}')
Py=$(awk -v a="$Y0" -v b="$Y1" 'BEGIN{printf "%.4f", (a+b)/2}')
Pz=$(awk -v a="$Z0" -v b="$Z1" 'BEGIN{printf "%.4f", (a+b)/2}')

# 来流矢量: 空气相对弹体 = -V_B, V_B = V(cos a cos b, sin b, sin a cos b)
read -r UX UY UZ <<<"$(awk -v V="$V" -v a="$ALPHA" -v b="$BETA" 'BEGIN{
  pi=atan2(0,-1); A=a*pi/180; B=b*pi/180;
  printf "%.6f %.6f %.6f", -V*cos(A)*cos(B), -V*sin(B), -V*sin(A)*cos(B) }')"
KVAL=$(awk -v V="$V" -v I="$I_TURB" 'BEGIN{printf "%.6g", 1.5*(I*V)^2}')
OMVAL=$(awk -v k="$KVAL" -v l="$L" 'BEGIN{printf "%.6g", sqrt(k)/(0.09^0.25*0.07*l)}')
# 参考面积/长度: 已在弹轴守卫段计算 (SREF/LREF, 迎流截面积 pi/4·d², d=横向最大尺寸)

mkdir -p "$DEST"
cp -r "$HERE/case_template/." "$DEST/"
mkdir -p "$DEST/constant/triSurface"
cp "$GEOM"/*.stl "$DEST/constant/triSurface/"

# ---- 按实际 STL 生成参数字典块 ----
GEN=""; REF=""; UBC=""; PBC=""; KBC=""; OBC=""; NBC=""; LIST=""
for f in $STLS; do
  s=${f%.stl}
  GEN+="    $s { type triSurfaceMesh; file \"$f\"; }"$'\n'
  # 薄舵单独级: fin_* 用 FIN_LEVEL, 其余 (body_*) 用 SURF_LEVEL
  case "$s" in
    fin_*) LVL=$FIN_LEVEL ;;
    *)     LVL=$SURF_LEVEL ;;
  esac
  REF+="        $s { level ($LVL $LVL); }"$'\n'
  UBC+="    $s { type noSlip; }"$'\n'
  PBC+="    $s { type zeroGradient; }"$'\n'
  KBC+="    $s { type kqRWallFunction; value uniform ${KVAL}; }"$'\n'
  OBC+="    $s { type omegaWallFunction; value uniform ${OMVAL}; }"$'\n'
  NBC+="    $s { type nutkWallFunction; value uniform 0; }"$'\n'
  LIST+="$s "
done

sub() { sed -i "s|$1|$2|g" "$3"; }

python3 - "$DEST" "$GEN" "$REF" "$UBC" "$PBC" "$KBC" "$OBC" "$NBC" "$LIST" <<'PY'
import sys, re, os
dest, gen, ref, ubc, pbc, kbc, obc, nbc, lst = sys.argv[1:10]
def rep(path, mapping):
    p = os.path.join(dest, path)
    s = open(p, encoding='utf-8').read()
    for k, v in mapping.items():
        s = s.replace(k, v)
    open(p, 'w', encoding='utf-8').write(s)
rep('system/snappyHexMeshDict', {'__SURFACES_GEOM__': gen, '__SURFACES_REFINE__': ref})
rep('0/U',     {'__SURFACES_U__': ubc})
rep('0/p',     {'__SURFACES_P__': pbc})
rep('0/k',     {'__SURFACES_K__': kbc})
rep('0/omega', {'__SURFACES_O__': obc})
rep('0/nut',   {'__SURFACES_N__': nbc})
rep('system/controlDict', {'__SURFACES_LIST__': lst.strip()})
PY

sub "__UINF__" "$UX $UY $UZ" "$DEST/0/U"
sub "__KVAL__" "$KVAL" "$DEST/0/k";        sub "__KIN__" "$KVAL" "$DEST/0/k"
sub "__OMEGAVAL__" "$OMVAL" "$DEST/0/omega"; sub "__OMEGAIN__" "$OMVAL" "$DEST/0/omega"
sub "__COFRX__" "$COFRX" "$DEST/system/controlDict"
sub "__COFRY__" "$COFRY" "$DEST/system/controlDict"
sub "__COFRZ__" "$COFRZ" "$DEST/system/controlDict"
sub "__BOXMIN__" "$BX0 $BY0 $BZ0" "$DEST/system/snappyHexMeshDict"
sub "__BOXMAX__" "$BX1 $BY1 $BZ1" "$DEST/system/snappyHexMeshDict"
sub "__LOCINMESH__" "$Px $Py $Pz" "$DEST/system/snappyHexMeshDict"
sub "__BOXLEVEL__" "$BOX_LEVEL" "$DEST/system/snappyHexMeshDict"

# 边界层自动档 (10-30 拟真度对齐): T1(SURF_LEVEL>=6) 开 3 层, T0 不加 — 不破坏 T0 一致性
LAYERS=${LAYERS:-0}
if [ "${SURF_LEVEL:-5}" -ge 6 ]; then LAYERS=3; fi
LAYERS_BLOCK=' ".*" { nSurfaceLayers 3; } '
if [ "$LAYERS" -gt 0 ]; then
  sub "__ADDLAYERS__" "true" "$DEST/system/snappyHexMeshDict"
  sub "__LAYERS__" "$LAYERS_BLOCK" "$DEST/system/snappyHexMeshDict"
else
  sub "__ADDLAYERS__" "false" "$DEST/system/snappyHexMeshDict"
  sub "__LAYERS__" "" "$DEST/system/snappyHexMeshDict"
fi
sub "__XL__" "$XL" "$DEST/system/blockMeshDict"; sub "__XU__" "$XU" "$DEST/system/blockMeshDict"
sub "__Y0__" "$Y0D" "$DEST/system/blockMeshDict"; sub "__Y1__" "$Y1D" "$DEST/system/blockMeshDict"
sub "__Z0__" "$Z0D" "$DEST/system/blockMeshDict"; sub "__Z1__" "$Z1D" "$DEST/system/blockMeshDict"
sub "__NX__" "$NX" "$DEST/system/blockMeshDict"; sub "__NY__" "$NY" "$DEST/system/blockMeshDict"
sub "__NZ__" "$NZ" "$DEST/system/blockMeshDict"

cat > "$DEST/CASEINFO" <<EOF
V=$V
alpha=$ALPHA
beta=$BETA
U_inlet=($UX $UY $UZ)
k_inlet=$KVAL
omega_inlet=$OMVAL
rho=$RHO
S_ref=$SREF
L_ref=$LREF
L_turb=$(awk -v l="$L" 'BEGIN{printf "%.4f", 0.07*l}')
CofR=($COFRX $COFRY $COFRZ)
length_unit=$UNIT
geom_dir=$GEOM
surfaces=$LIST
EOF

echo "case -> $DEST"
echo "  geom L=${L}m unit=$UNIT x-extent=${EX} (弹轴守卫过)  surfaces: $LIST"
echo "  U_inlet=($UX, $UY, $UZ)  k=$KVAL omega=$OMVAL"
echo "  block ${NX}x${NY}x${NZ}, 域 x[$XL,$XU] y[$Y0D,$Y1D] z[$Z0D,$Z1D]"
