# -*- coding: utf-8 -*-
"""restructure_audit.py — 重构后引用健康四项验收 (主线审查, 2026-12-15)
项1 guidance_sim 残留分类 / 项2 py 冒烟 / 项3 sh 冒烟 / 项4 gitignore 覆盖验证"""
import os, re, subprocess, py_compile, sys

os.chdir(r'D:\WindTunnelSuite')
print('='*20, '项1: guidance_sim 残留分类')
skip_dirs = {'.git', '.venv', 'devlog', 'memory', 'node_modules', '__pycache__',
             'legacy-windtunnel', 'cmake', 'cmake_x', 'repro', 'recheck_1215', 'tmp'}
archive_pat = re.compile(r'docs[/\\](project_review|aeroacoustic|acceptance_10|compute_node|migration_)', re.I)
hits = {'A_must_fix': [], 'B_note': [], 'C_archive': []}
for root, dirs, files in os.walk('.'):
    dirs[:] = [d for d in dirs if d not in skip_dirs]
    for f in files:
        if not f.endswith(('.py', '.sh', '.bat', '.vbs', '.md', '.json', '.html', '.js')):
            continue
        p = os.path.join(root, f)
        if 'docs' + os.sep + 'legacy-windtunnel' in p or 'restructure_audit' in f:
            continue
        try:
            fh = open(p, encoding='utf-8', errors='replace')
            for i, ln in enumerate(fh, 1):
                if 'guidance_sim' in ln:
                    if '旧路径' in ln or '旧值' in ln or '12-15' in ln or 'guidance_sim→dart' in ln or '老克隆' in ln:
                        hits['B_note'].append((p, i, ln.strip()[:90]))
                    elif archive_pat.search(p):
                        hits['C_archive'].append((p, i))
                    else:
                        hits['A_must_fix'].append((p, i, ln.strip()[:90]))
            fh.close()
        except Exception:
            pass
for k, v in hits.items():
    print('%s: %d' % (k, len(v)))
    for item in v[:12]:
        print('   ', item)

print()
print('='*20, '项2: Python 语法冒烟 (dart/ + wt_jobs/lib 新增8件)')
targets = []
for root, dirs, files in os.walk('dart'):
    dirs[:] = [d for d in dirs if d not in {'.venv', '__pycache__'}]
    targets += [os.path.join(root, f) for f in files if f.endswith('.py')]
for nm in ['viol_audit', 'fin_sym', 'body_sym', 'asm_closure', 'render_sleeve_band',
           'render_sleeve_xray', 'render_groove_section', 'render_groove_v2']:
    targets.append('wt_jobs/lib/%s.py' % nm)
fail = []
for t in targets:
    try:
        py_compile.compile(t, doraise=True)
    except Exception as e:
        fail.append((t, str(e)[:80]))
print('py 冒烟: %d 件, 失败 %d %s' % (len(targets), len(fail), fail if fail else ''))

print()
print('='*20, '项3: shell 脚本 bash -n 冒烟')
sh_targets = []
for base in ['openfoam/airframe-sweep', 'openfoam/airframe-sweep/sweep_packs', 'wt_jobs/fleet_ops', 'wt']:
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in {'node_modules'}]
        sh_targets += [os.path.join(root, f) for f in files if f.endswith('.sh')]
sh_fail = []
for s in sh_targets:
    r = subprocess.run(['bash', '-n', s.replace(os.sep, '/')], capture_output=True, text=True)
    if r.returncode != 0:
        sh_fail.append((s, r.stderr.strip()[:80]))
print('sh 冒烟: %d 件, 失败 %d' % (len(sh_targets), len(sh_fail)))
for s, e in sh_fail:
    print('   ', s, '|', e)

print()
print('='*20, '项4: gitignore 覆盖验证')
r = subprocess.run(['git', 'status', '--short'], capture_output=True, text=True)
untracked = [l[3:].strip('"') for l in r.stdout.splitlines() if l.startswith('??')]
bad_patterns = re.compile(r'(cmake|\.stl$|\.vtk$|\.mat$|\.raw$|poses|\.exe$|\.zip$|BuildTools)', re.I)
bad = [u for u in untracked if bad_patterns.search(u) and 'opencl_headers' not in u]
print('未跟踪 %d 项, 违规 %d: %s' % (len(untracked), len(bad), bad[:6] if bad else '无'))
r2 = subprocess.run(['git', 'ls-files'], capture_output=True, text=True)
tracked_cmake = [l for l in r2.stdout.splitlines() if 'cmake' in l.lower()]
print('跟踪中含 cmake: %d 件 %s' % (len(tracked_cmake), tracked_cmake[:3] if tracked_cmake else ''))
print()
print('=== 验收结论 ===')
ok1 = len(hits['A_must_fix']) == 0
ok2 = len(fail) == 0
ok3 = len(sh_fail) == 0
ok4 = len(bad) == 0 and len(tracked_cmake) == 0
print('项1 引用残留: %s | 项2 py: %s | 项3 sh: %s | 项4 ignore: %s' % (
    'PASS' if ok1 else 'FAIL', 'PASS' if ok2 else 'FAIL',
    'PASS' if ok3 else 'FAIL', 'PASS' if ok4 else 'FAIL'))
