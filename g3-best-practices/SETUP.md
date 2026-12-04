# G3 access

Access comes from the faculty group. The group owner asks COECIS Research IT to add the NetID; membership shows as the groups `en-cc-g3-cluster-users` and `en-cc-g3-<group>-users` in `id`.

## Network

G3 accepts ssh from the campus network or the CU VPN only. CU VPN: Cisco Secure Client, server `cuvpn.cuvpn.cornell.edu`, group `Two-Step_Login`, username the plain NetID, second password `push`. Some home ISPs drop traffic to the VPN server; a phone hotspot works (observed 2026-11-21). A machine that cannot reach the VPN cannot drive G3.

## SSH

Merge both host blocks from [assets/ssh_config](assets/ssh_config) into `~/.ssh/config` without replacing other hosts. Set the NetID. Create the socket directory: `mkdir -p ~/.ssh/sockets && chmod 700 ~/.ssh/sockets`. Check that `ssh -G g3` and `ssh -G g3-batch` print the same `controlpath`, and that `ssh g3-batch true` fails at once when no socket exists.

The human runs `ssh g3` in a real terminal and types the NetID password. There is no Duo prompt. The password prompt closes after about two minutes, and a pane that runs only `ssh g3` closes with it; open a shell pane and type `ssh g3` there. Never ask for the password in chat.

The agent checks `ssh -O check g3` and then uses `ssh g3-batch ...`. The master stays alive after the terminal closes (`ControlPersist`). Sleep or a network change, which includes a VPN drop, ends it; then the human logs in again.

Public-key login: sshd reports `PubkeyAuthentication yes` and the site guide does not mention keys. A key in `~/.ssh/authorized_keys` gives the workstation access with no password. Install one only when the owner says so.

## First login checks

Run these read-only checks and record the results in [references/cluster-context.md](references/cluster-context.md) with the date:

```sh
ssh g3-batch 'bash -lc "sacctmgr -nP show assoc user=\$USER format=cluster,account,partition,qos,defaultqos"'
ssh g3-batch 'bash -lc "sacctmgr -nP show qos format=name,priority,maxwall,grptres,preempt,preemptmode"'
ssh g3-batch 'bash -lc "sinfo -N -p g3 -O NodeList:16,Gres:36,GresUsed:44,StateCompact:8"'
ssh g3-batch 'df -h \$HOME /tmp'
```

Slurm is on `PATH` in a login shell only (`/usr/local/slurm/current/bin`), so every remote Slurm command runs under `bash -lc`.

## Toolchain

The login node has system Python 3.12.3 and no uv. Install the project's pinned uv with the versioned installer (`curl -LsSf https://astral.sh/uv/<version>/install.sh | sh`); it lands in `~/.local/bin` and adds itself to `.profile` and `.bashrc`. Install Python with `uv python install <version>` inside a job. Home is NFS, so the compute nodes see the same files.
