---
name: g3-best-practices
description: Set up Cornell G3 (COECIS) cluster access, stage environments and data, and submit, monitor, or debug its Slurm jobs on B300 and B200 GPUs.
---

# Cornell G3

G3 is the COECIS research cluster: one Slurm cluster, x86, Ubuntu 24.04, B300 and B200 GPU nodes, group NFS homes. Site guide: <https://it.coecis.cornell.edu/researchit/g3/>. Account, QoS, storage paths and versions are inputs: read them from a current `sacctmgr show assoc` listing and from [references/cluster-context.md](references/cluster-context.md), which holds the dated observations.

| | G3 |
|---|---|
| Login | `g3-login-01` / `g3-login-02.coecis.cornell.edu`; NetID password, no Duo; campus network or CU VPN |
| GPUs | B300 (`nvidia_b300_sxm6_ac`, 275 GB) on 17 nodes × 8; B200 (`nvidia_b200`) on 2 nodes × 8 |
| Partitions | `g3` (default, batch) and `g3-interactive` (8 h); `srun` and `salloc` route to `g3-interactive` |
| QoS | group QoS (priority 100, 24 h, group-wide GPU cap) preempts QoS `g3` (priority 10, 24 h, requeue); no default QoS |
| Software | no site Python stack to rely on; project venvs built with uv in `$HOME`; Apptainer and Anaconda under `/share/apps/software` |
| Storage | `$HOME` on the group NFS server (shared by all nodes); `/scratch` node-local on compute nodes only; `/tmp` small and auto-cleared |
| Network | login and compute nodes reach PyPI, Hugging Face, GitHub and S3 |

## Task routes

- First access, VPN, ssh aliases, toolchain: [SETUP.md](SETUP.md) and [assets/ssh_config](assets/ssh_config).
- Environments, submission, preemption, monitoring: [references/jobs.md](references/jobs.md) and [assets/job_template.sbatch](assets/job_template.sbatch).
- What was measured, and when: [references/cluster-context.md](references/cluster-context.md). Add each new observation there with its date; replace a fact when a newer check contradicts it.

## Connection discipline

- The human logs in with `ssh g3` in a real terminal. Never ask for the password in chat.
- Automation uses `g3-batch` only: `ssh g3-batch ...`, `rsync ... g3-batch:path`. With no live socket it fails at once and makes no login attempt. Never run `ssh`, `rsync` or `scp` against `g3` from an agent: with no socket, `ControlMaster auto` opens a new connection and sends failed password attempts.
- Check `ssh -O check g3` before each batch of commands. The socket ends on sleep, on a network change and on a VPN drop. A dead socket is a hand-off to the human, not a retry.
- Remote Slurm commands need a login shell: `ssh g3-batch 'bash -lc "squeue --me"'`.
- With no socket but an open terminal pane on the login node, an agent can drive that pane (send a command with an end marker, capture the output). Use this for inspection only; ask for an `ssh g3` login for transfers and long work.
- Agent shells: run multiplexed ssh calls outside the command sandbox. A local `timeout` kills only the ssh client; the remote command keeps running.

## Compute discipline

- The login nodes serve more than 100 users and are for submission only. Heavy processes are killed without warning. Build environments, compile and run tests inside a job; a CPU-only `sbatch` (no `--gres`) under the group QoS starts at once.
- GPU allocations are for GPU steps. Build the environment in a CPU-only job, then test it in a short GPU job with `--dependency=afterok`.
- Always pass `--account`, `--qos`, `--time`, `--mem`, `--cpus-per-task` and a typed `--gres`. Defaults are 1 CPU, 1 GB per CPU and 4 h.
- The group QoS caps GPUs for the whole group, not per user. Check `squeue -A <account>` before a large submission and leave room for the other members, or agree the use with them.
- Jobs under QoS `g3` are preempted by any group QoS. The cluster default is no requeue; submit with `sbatch --requeue` and make the workload resume from its newest checkpoint. Maintenance (2nd and 4th Wednesday, 2 pm) terminates running batch jobs and requeues them; interactive jobs end.
- `srun` and `salloc` are limited to 8 h. Work that needs up to 24 h goes through `sbatch`. Longer runs split into legs that resume from a checkpoint.
- Checkpoints, environments and caches live on NFS under `$HOME`. `/scratch` is per node, shared with other users and never cleaned for you: write under `/scratch/$USER/$SLURM_JOB_ID`, copy results to NFS and delete the directory at job end.
- Keep an environment and every path a pending job cites unchanged. Do not resync a checkout while a pending job reads it.
- Preserve project runtime pins. A new environment starts from the project's pins; record every compatibility exception. The site documents no backup of `$HOME`: keep artifacts of record off the cluster.

## Data

The site guide does not cover restricted data; the COECIS Data Security Plan page is <https://it.coecis.cornell.edu/researchit/dsp/>. Home directories are mode 700 on a group NFS server, and `/scratch` is shared by all users of a node. Before staging governed or identifiable data, get the data owner's explicit approval and follow the project's data rules. Code and public models need no such step.

## Approval and validation

A job that uses GPUs consumes the group's cap. Approval names the hardware, count, duration and purpose; a changed term needs a new go. Report prepared, submitted, running, completed and workload-validated as different states. A completed job is not a validated workload: read its log and check the device it ran on (`nvidia-smi` name, driver, `torch.cuda.get_device_capability`). Do not repair a submitted job with `scontrol update`; cancel it and submit a new one.
