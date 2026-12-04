# Environments, submission and monitoring

## Environments

Home is NFS and visible on every node, so one build serves all jobs. Build with the project's pinned uv, inside a job:

```sh
#SBATCH --account=ACCOUNT --qos=GROUP_QOS --partition=g3 --cpus-per-task=8 --mem=32g --time=00:30:00
export PATH="$HOME/.local/bin:$PATH"
uv python install <version>
uv venv --python <version> "$HOME/.venvs/<name>"
uv pip install --python "$HOME/.venvs/<name>/bin/python" --requirement <pinned requirements>
```

Use a new dated path for each environment of record and do not change it after a job cites it. A torch environment is 7 to 20 GB. A project whose lockfile cites a private git dependency cannot run `uv sync` on G3 without GitHub credentials on the cluster; stage a requirements file or a payload instead, and do not put tokens on the cluster without the owner's go.

Then test on the target GPU type in a short job chained with `sbatch --dependency=afterok:<build job>`: print `torch.__version__`, `torch.version.cuda`, `torch.cuda.get_arch_list()`, the device name and capability, and run one forward and one backward pass. `get_arch_list()` is empty on a node with no GPU; that is not a failure.

Set `HF_HOME` to an NFS path for staging commands and for jobs. Compute nodes have internet, so a job can download models; for provenance, download and pin revisions before the run and record them.

## Staging code

```sh
git ls-files -z --cached --others --exclude-standard | rsync -a -e ssh --from0 --files-from=- ./ g3-batch:<repo>/
```

This copies tracked and untracked-but-not-ignored files and leaves ignored data trees on the workstation. Record the source commit beside the copy.

## Submission

- Batch: `sbatch --account=ACCOUNT --qos=GROUP_QOS --requeue job.sbatch`. Slurm prints `No '<qos>' partition; QoS '<qos>' routed to g3`; that is normal.
- Interactive: `srun --account=ACCOUNT --qos=GROUP_QOS --gres=gpu:nvidia_b300_sxm6_ac:1 -c 8 --mem=32g -t 30 --pty bash`. It lands on `g3-interactive` (8 h cap) and does not requeue.
- GPU types: `--gres=gpu:nvidia_b300_sxm6_ac:N` or `--gres=gpu:nvidia_b200:N`. An untyped request can land on either type.
- Free GPUs: `sinfo -N -p g3 -O NodeList:16,Gres:36,GresUsed:44,StateCompact:8`. The group QoS preempts QoS `g3` jobs when no GPU is free, so a group-QoS job normally starts within seconds.
- Low-priority overflow: `--qos=g3` has no group cap and can be preempted at any time. Use it only for work that checkpoints and resumes.
- Add `--signal=B:SIGTERM@900`; the script catches SIGTERM, saves a checkpoint to NFS and exits. Request wall time below the 24 h MaxWall.

## Monitoring

`squeue --me` for live state; `sacct -n -X -j <ids> -o jobid,state,elapsed,nodelist,exitcode` for finished jobs. One poller at a time, at a modest interval, and it exits when every job is terminal. Read the job log before reporting success. Cancel with `scancel <jobid>`.

## Off-cluster transfer

Compute and login nodes reach S3 over HTTPS. Move checkpoints with presigned PUT URLs and `curl` from the cluster, so the cluster holds no cloud credentials. Do not relay large files through the workstation.
