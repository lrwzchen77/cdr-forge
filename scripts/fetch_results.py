#!/usr/bin/env python3
"""从 C550 拉取一次运行的结果文件到本地 results/ 目录。

用法（连接信息只从环境变量读取，不写入仓库）：
    export AB_SSH_HOST=<ip>  AB_SSH_PORT=<port>  AB_SSH_USER=<user>  AB_SSH_PWD=<password>
    python scripts/fetch_results.py full:results/base steps50:results/adv_steps50

每个 `remote_run:local_dir` 会拉取：
  run.log, steps.yaml, config/*.yaml,
  final_ranked_designs/all_designs_metrics.csv,
  final_ranked_designs/final_designs_metrics_*.csv,
  final_ranked_designs/results_overview.pdf,
  final_ranked_designs/final_6_designs/*.cif,
  mx_samples.log（如存在）。
"""
import os
import sys
from pathlib import Path

import paramiko

REMOTE_ROOT = os.environ.get("AB_REMOTE_ROOT", "/data/antibody_work/runs")
HOST = os.environ["AB_SSH_HOST"]
PORT = int(os.environ["AB_SSH_PORT"])
USER = os.environ["AB_SSH_USER"]
PWD = os.environ["AB_SSH_PWD"]

pair_args = sys.argv[1:]
if not pair_args:
    sys.exit("usage: fetch_results.py <remote_run>:<local_dir> [...]")

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, port=PORT, username=USER, password=PWD, timeout=20,
               allow_agent=False, look_for_keys=False)
sftp = client.open_sftp()


def get(remote, local):
    local = Path(local)
    local.parent.mkdir(parents=True, exist_ok=True)
    try:
        sftp.stat(remote)
    except IOError:
        print(f"skip {remote}")
        return
    sftp.get(remote, str(local))
    print(f"OK  {remote} -> {local} ({local.stat().st_size} bytes)")


for pair in pair_args:
    run, local_dir = pair.split(":", 1)
    base = f"{REMOTE_ROOT}/{run}"
    local = Path(local_dir)
    for rel in ("run.log", "steps.yaml", "filter.log", "mx_samples.log"):
        get(f"{base}/{rel}", local / Path(rel).name)
    # configs
    try:
        for name in sftp.listdir(f"{base}/config"):
            if name.endswith(".yaml"):
                get(f"{base}/config/{name}", local / "config" / name)
    except IOError:
        pass
    fr = f"{base}/final_ranked_designs"
    try:
        for name in sftp.listdir(fr):
            if name.endswith(".csv") or name.endswith(".pdf"):
                get(f"{fr}/{name}", local / name)
    except IOError:
        pass
    # top structures
    try:
        top_dir = f"{fr}/final_6_designs"
        for name in sftp.listdir(top_dir):
            if name.endswith(".cif"):
                get(f"{top_dir}/{name}", local / "final_6_designs" / name)
    except IOError:
        pass

sftp.close()
client.close()
print("FETCH_DONE")
