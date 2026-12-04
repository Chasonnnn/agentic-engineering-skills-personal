# Cluster context: dated observations

Facts here were read from the live cluster or the site guide on the date shown. Verify before relying on one for a submission; update the entry and its date when a check differs.

## Access and association (2026-11-21, rechecked 2026-12-04)

- Hosts `g3-login-01` and `g3-login-02.coecis.cornell.edu`. NetID password, no Duo. The sshd configuration allows public-key login; the site guide does not mention keys.
- Association of a group member: cluster `g3`, account `<group>`, QoS `g3,<group>`, no default QoS, no partition restriction. The group's account and QoS carry the same name.
- Group QoS: priority 100, MaxWall 24 h, a GrpTRES GPU cap for the whole group (read it with `sacctmgr show qos`), preempts `g3`. QoS `g3`: priority 10, MaxWall 24 h, PreemptMode requeue.

## Scheduler (2026-12-04)

- Slurm 25.05.8, binaries in `/usr/local/slurm/current/bin` (login shells only). `PreemptType=preempt/qos`, `PreemptMode=REQUEUE`, `JobRequeue=0`, `SelectTypeParameters=CR_CORE_MEMORY,CR_PACK_NODES`, cgroup task containment, `DefMemPerCPU=1000`.
- Partition `g3`: default, DefaultTime 4 h, MaxTime unlimited at the partition (the QoS sets 24 h), `AllowQos=ALL`, billing `cpu=0,gres/gpu=1`. Partition `g3-interactive`: 8 h, same nodes.
- `srun` with the group QoS printed `No '<group>-interactive' partition; interactive QoS '<group>' routed to g3-interactive`. `sbatch` printed `No '<group>' partition; QoS '<group>' routed to g3`.
- A CPU-only `sbatch` (no `--gres`) under the group QoS was accepted and started at once.

## Hardware (2026-12-04)

- `g3-compute-01` to `-16` and `-19`: 8 × B300 (`nvidia_b300_sxm6_ac`, 275,040 MiB each), 256 CPUs, about 2 TB RAM, features `itsg,b300,g3`. `g3-compute-17`, `-18`: 8 × B200 (`nvidia_b200`), 224 CPUs.
- Driver differs by node: 610.43.02 on `g3-compute-14`, 620.70.06 on `g3-compute-19`. B300 compute capability 10.3. Site guide lists CUDA 13.3 and cuDNN 9.25.1.
- Load at 3 pm on a Friday: 4 of 136 B300 free, all 16 B200 in use.
- Login node: 32 cores, 94 GB RAM, Ubuntu 24.04, open files limit 1024.

## Storage and network (2026-12-04)

- `/home/<netid>` is an export of the group's NFS server; `df` shows a 40 T volume. `quota` is not available to users; the guide states no quota and no backup policy. A group has a `/share/<group>` directory only when it runs its own data server.
- `/scratch` exists on compute nodes only: node-local, 24 T, 11 T free on `g3-compute-14`, one directory per user plus shared `hf` and `hf_cache` directories made by other users. `/tmp` is 15 G and auto-cleared. The guide names `/scratch/datasets` for shared datasets (not checked).
- `/share/apps/software`: anaconda3, apptainer (modules `apptainer-1.4.0`, `apptainer-1.4.5`), and licensed engineering packages.
- PyPI, Hugging Face, GitHub and S3 answer from the login node; PyPI and Hugging Face answer from a compute node.

## Checks run (2026-12-04)

| Check | Result |
|---|---|
| `srun`, 1 B300: `nvidia-smi`, scratch, internet, `uv python install` | started in seconds; all passed |
| `sbatch`, CPU only: build a venv with uv (78 packages, torch included) | completed in 2 min 43 s; 7.3 G |
| `sbatch`, 1 B300: Python 3.14.6, torch 2.10.0+cu128, transformers 4.57.6 | CUDA available; arch list has `sm_100` and `sm_120`; fp32 matmul, bf16 attention and one backward step passed |

## Not yet established

- Result parity between G3 (B300) and Empire (H100) for the same recipe and seed.
- Whether public-key login is permitted by site policy.
- Home quota, backup policy, and the rules for restricted data on G3.
- Behaviour of a real preemption and of the maintenance requeue for a group-QoS job.
- vLLM and QLoRA environments on B300 (only a plain torch and transformers environment was tested).
