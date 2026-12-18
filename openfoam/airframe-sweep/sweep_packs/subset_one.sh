#!/bin/bash
# subset_one.sh v2 — 对单个 case 执行封闭腔剔除 (topoSet regionToCell + subsetMesh)
# 用法: subset_one.sh <CASE绝对路径>
# 2026-12-18 修: insidePoint 改为 blockMesh 域上游来流区 (bbox x-min 外推), 旧公式 (几何 bbox 中心 -x 0.35L)
# 在 v1 (弹轴 X) 上落进几何内部/腔内 → regionToCell 'Did not find in mesh'. 上游远场点必在主流体区.
CASE="$1"
[ -z "$CASE" ] && { echo "usage: subset_one.sh <CASE>"; exit 1; }
cd "$CASE" || { echo "NOCASE $CASE"; exit 1; }
source /opt/openfoam12/etc/bashrc 2>/dev/null
unset DISPLAY; export HWLOC_COMPONENTS=-gl

# insidePoint: blockMesh 域 x-min 再往上游 0.05*L (v1 弹轴=X, 来流从 -x 进)
TOPOMAIN=$(python3 - "$CASE/constant/polyMesh/bounds" "$CASE/constant/triSurface" <<'PYEOF'
import sys, os, struct, glob, re
# bounds 从 polyMesh/bounds 读 (blockMesh 后存在); 无则从 STL bbox 推
bp = sys.argv[1]
lo=[1e9]*3; hi=[-1e9]*3
if os.path.exists(bp):
    t = open(bp).read()
    m = re.search(r'\(\s*(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\)\s*\(\s*(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\)', t)
    if m:
        lo = [float(m.group(i)) for i in (1,2,3)]
        hi = [float(m.group(i)) for i in (4,5,6)]
if lo[0] > 1e8:
    g = sys.argv[2]
    for f in glob.glob(os.path.join(g,'*.stl')):
        d=open(f,'rb').read()
        if d[:5].lower()==b'solid' and b'facet' in d[:400]:
            pts=[tuple(float(x) for x in l.split()[1:4]) for l in d.decode('utf-8','ignore').splitlines() if l.strip().startswith('vertex')]
        else:
            nn=struct.unpack('<I',d[80:84])[0]; pts=[]
            for i in range(nn):
                v=struct.unpack('<12fH', d[84+i*50:84+i*50+50])[3:12]
                pts += [v[0:3], v[3:6], v[6:9]]
        for p in pts:
            for j in range(3):
                lo[j]=min(lo[j],p[j]); hi[j]=max(hi[j],p[j])
l = hi[0]-lo[0]
print('%.4f %.4f %.4f' % (lo[0]+0.02*l, (lo[1]+hi[1])/2, (lo[2]+hi[2])/2))
PYEOF
)
echo "insidePoint=($TOPOMAIN)"

cat > system/topoSetDict <<EOF2
/*--------------------------------*- C++ -*----------------------------------*/

FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      topoSetDict;
}

actions
(
    {
        name    mainRegion;
        type    cellSet;
        action  new;
        source  regionToCell;
        insidePoints (($TOPOMAIN));
    }
);

EOF2

topoSet > log.topoSet 2>&1 && subsetMesh mainRegion -overwrite > log.subset 2>&1 && echo SUBSET-OK || echo SUBSET-FAIL
