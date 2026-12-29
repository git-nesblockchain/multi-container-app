# Disk PC Multi-Container / Docker Tool Image

This is an independent, read-only storage-report example inside the original Docker tutorial fork. The existing todo application is preserved. It uses an existing Windows host agent's JSON Lines health report rather than mounting Windows disks or the Docker socket.

One shared image `nes/disk-pc-tools:0.1.0` runs three independent services and one on-demand toolbox:
- disk-policy: inspect disk usage against 75% threshold.
- docker-health: summarize Engine, WSL, Compose, Buildx and container health.
- disk-report: combined report, every 30 minutes.
- docker-tool: one-shot policy, health, report, or SHA-256 of the selected JSON record (not a disk integrity check).

Use an existing read-only report directory containing health.jsonl. Expected JSON keys: time (ISO-8601 with offset), disks (drive letter, used_percent, free_gib), engine, wsl, compose, buildx, containers (running, unhealthy). The reader handles missing, invalid or stale reports; a valid report must be at most 40 minutes old. Health probe verifies report freshness, not disk health.

PowerShell, after verifying adequate free disk space and stopping no existing workloads:

```powershell
Set-Location disk-pc
$env:DISK_REPORT_DIR = 'PATH_TO_EXISTING_REPORT_DIRECTORY'
docker compose config --quiet
docker compose build disk-policy
docker compose up -d --no-build
docker compose ps
docker compose --profile tools run --rm docker-tool report --once
docker compose --profile tools run --rm docker-tool hash
```

The image must be built locally before starting the services. No external ports, network, privileged mode, Docker socket or disk roots are mounted. No automatic sync, freeze, restore, deletion or upgrade. Existing source repositories and SDKs remain separate; a Docker image is not a backup of live containers or volumes. The image does not contain any private source, real disk inventory or credentials. The host-side producer must be maintained separately. Docker Desktop disk storage must be verified before any build.
