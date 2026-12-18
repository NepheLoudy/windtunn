#!/bin/bash
# v1 判定批驱动 v2 (模块3 第一阶段): V=13, α∈{+10,+15,+20,-5}, δ∈{0,±10,±20}, β=0
# 2026-12-18: 修 insidePoint (subset 步) + source 前置 + 自写日志
exec > /root/judge3_v2.log 2>&1
source /opt/openfoam12/etc/bashrc 2>/dev/null
unset DISPLAY; export HWLOC_COMPONENTS=-gl
SW=/root/work/windtunnel/openfoam/airframe-sweep
cd $SW/sweep_packs
ROOT=/root/sweep_pack_work/JUDGE3_v1
mkdir -p $ROOT
echo "START $(date)"
for D in 0 10 -10 20 -20; do
  GEOM_D=$SW/geom_judge_v1/de_${D}
  mkdir -p $GEOM_D
  if [ "$D" = "0" ]; then
    cp $SW/cad/v1/cfd/*.stl $GEOM_D/
  else
    python3 $SW/deflect_stl.py $SW/cad/v1/cfd/airframe_assembly.json --de $D --out $GEOM_D || { echo DEFLECT-FAIL de=$D; continue; }
  fi
  for A in 10 -5 15 20; do
    CASE=$ROOT/case_V13_a${A}_d${D}
    if [ -f "$CASE/results.json" ]; then echo skip $CASE; continue; fi
    rm -rf $CASE
    if ! SURF_LEVEL=5 FIN_LEVEL=7 BOX_LEVEL=3 GEOM_DIR=$GEOM_D bash $SW/make_case.sh 13 $A 0 $CASE > /dev/null 2>&1; then
      echo MAKE-FAIL $CASE; continue
    fi
    ( cd $CASE && blockMesh > log.blockMesh 2>&1 && snappyHexMesh -overwrite > log.snappy 2>&1 ) || { echo MESH-FAIL $CASE; continue; }
    # subset 封闭腔剔除 (evt_177/179): insidePoint = bbox xmin-0.10 (上游来流区, 必在主流体区)
    bash /root/subset_one.sh $CASE || { echo SUBSET-FAIL $CASE; continue; }
    sed -i "s/numberOfSubdomains 8;/numberOfSubdomains 6;/" $CASE/system/decomposeParDict
    ( cd $CASE && rm -rf processor* && decomposePar > log.decomposePar 2>&1 )
    ( cd $CASE && OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1 mpirun -iface lo -np 6 foamRun -parallel > log.foamRun 2>&1 )
    python3 $SW/post_process.py $CASE --mass-props $SW/cad/v1/cfd/mass_properties.json --json $CASE/results.json --out $ROOT/table.csv 2>&1 | tail -1
    echo DONE $CASE
    rm -rf $CASE/processor* $CASE/[1-9]*
  done
done
echo JUDGE3-V1-ALL-DONE $(date)
