# Windows setup

Trove builds and runs on Windows 11 without Docker, in a clearly labeled **local development mode**. Installing Docker later turns on the secure sandbox automatically, with no code changes. This page has the exact steps for both.

## 1. What works today without Docker

- `trove doctor`, `trove init`, `trove check`, `trove fix`, `trove report` and `trove certify` on the bundled `examples/` tasks, using the `local` sandbox provider.
- `pnpm dev`: the embedded Postgres, the web app on http://localhost:3000 and a worker.
- All tests except the Docker sandbox security suite, which is skipped with a message until Docker is installed.

The `local` provider is **not a security boundary**. It runs plain subprocesses in temp directories with timeouts, output caps, a scrubbed environment and a Windows Job Object for memory and process-tree limits. Network isolation is not enforced, and leakage reports say so. Tasks outside `examples/` need the explicit `--unsafe-local` flag.

## 2. Prerequisites (check once)

Run these in PowerShell:

```powershell
node --version        # v22.12 or newer (tested with v24.13.0)
pnpm --version        # 10.x (tested with 10.28.1)
git --version         # Git for Windows also provides Git Bash, which runs shell graders
py -3.12 --version    # Python 3.12 (3.13 also works); 3.14 is not used for the engine
```

### uv (Python package manager)

uv was installed with pip into the user site, which is not on `PATH`:

```powershell
python -m pip install --user uv
```

The repository scripts find it automatically (`scripts/uv.mjs` checks `PATH`, then `%APPDATA%\Python\Python3xx\Scripts\uv.exe`, then `py -m uv`). To call `uv` directly, add `%APPDATA%\Python\Python314\Scripts` to your user `PATH`, or install the standalone build instead:

```powershell
winget install --id=astral-sh.uv -e
```

### Optional toolchains for task languages

- **C++ tasks:** any `g++` or `clang++` on `PATH`. This machine has MSYS2 `g++` 15.2 in `C:\msys64\ucrt64\bin`. Candidates are linked with `-static`, so MSYS2 binaries run without their DLL folder on `PATH`.
- **JavaScript/TypeScript tasks:** Node.js (already installed).
- **Terminal tasks:** Git Bash. Trove resolves `C:\Program Files\Git\bin\bash.exe` explicitly and never uses `C:\Windows\System32\bash.exe`, which is the WSL launcher. Override with `TROVE_BASH`.

## 3. First run

From the repository root (`E:\Github\trove`):

```powershell
pnpm install
node scripts/uv.mjs sync --all-packages
pnpm trove doctor
pnpm dev
```

`pnpm dev` starts the embedded Postgres in `.data\postgres`, applies migrations, then runs the web app and a worker. Press Ctrl+C to stop everything.

## 4. Install Docker Desktop with the WSL 2 backend (recommended)

Source: Docker's WSL 2 backend documentation, https://docs.docker.com/desktop/features/wsl/ (checked 2026-11-02). It requires WSL 2.1.5 or newer; this machine already has WSL 2 with Ubuntu.

1. Update WSL and make sure Ubuntu runs as WSL 2:

   ```powershell
   wsl --update
   wsl -l -v                       # the VERSION column must show 2
   wsl --set-version Ubuntu 2      # only if it shows 1
   ```

2. Install Docker Desktop:

   ```powershell
   winget install -e --id Docker.DockerDesktop
   ```

   If Docker Engine or the Docker CLI was ever installed directly inside the Ubuntu distro, uninstall it first; Docker's docs require this.

3. Start Docker Desktop from the Start menu, then open **Settings**:
   - **General:** select **Use WSL 2 based engine**, then **Apply**.
   - **Resources → WSL Integration:** enable integration for Ubuntu, then **Apply**.

4. Verify from PowerShell:

   ```powershell
   docker version
   docker run --rm hello-world
   pnpm trove doctor               # "Sandbox provider" now shows docker
   ```

5. Run the sandbox security suite. It must defeat fork bombs, memory bombs, disk fill, infinite output, network egress, host-file reads, privilege escalation, sleeping past the timeout, zombies and leftover containers:

   ```powershell
   node scripts/uv.mjs run pytest -m docker -v
   ```

From now on `trove check` selects the `docker` provider automatically. It runs with `--network none`, a read-only root plus a tmpfs workdir, `--cap-drop ALL`, `no-new-privileges`, the default seccomp profile, a non-root user, and CPU, memory and pids limits.

## 5. Optional: gVisor (`runsc`) for the strongest isolation

gVisor needs a Docker Engine that you control inside Linux. Docker Desktop's engine runs in its own utility VM, so `runsc` installed in Ubuntu does not register with it. To use gVisor, run Docker Engine inside the Ubuntu WSL distro **instead of** Docker Desktop, and run Trove from inside WSL.

Source: https://gvisor.dev/docs/user_guide/install/ (checked 2026-11-02).

Inside Ubuntu (`wsl -d Ubuntu`), with Docker Engine installed and systemd enabled (`/etc/wsl.conf` → `[boot]` → `systemd=true`):

```bash
sudo apt-get update && sudo apt-get install -y apt-transport-https ca-certificates curl gnupg
curl -fsSL https://gvisor.dev/archive.key | sudo gpg --dearmor -o /usr/share/keyrings/gvisor-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/gvisor-archive-keyring.gpg] https://storage.googleapis.com/gvisor/releases release main" | sudo tee /etc/apt/sources.list.d/gvisor.list > /dev/null
sudo apt-get update && sudo apt-get install -y runsc
# The apt package configures Docker automatically. To configure it by hand:
sudo runsc install
sudo systemctl reload docker
docker run --rm --runtime=runsc hello-world
```

If the apt line differs from the official page when you read it, the official page wins. `trove doctor` reports `gVisor (runsc): available`, and the Docker provider then adds `--runtime=runsc` automatically.

## 6. Troubleshooting

| Symptom | Fix |
|---|---|
| `pnpm dev` says port 3000 is in use | Another dev server is still running. Find it with `Get-NetTCPConnection -LocalPort 3000` and stop that process. |
| The database won't start after a crash | `scripts/db.mjs` removes a stale `postmaster.pid` automatically. If it still fails, stop any `postgres.exe` processes and retry. Delete `.data\postgres` to reset the local database (this erases local data). |
| Shell graders fail with `$'\r': command not found` | A file was checked out with CRLF endings. The repository's `.gitattributes` forces LF; run `git add --renormalize .` after editing it. |
| A C++ candidate fails with exit code `0xC0000135` | The binary can't find its DLLs. Keep `-static` linking (the default) or put the compiler's `bin` folder on `PATH`. |
| `trove doctor` shows bash as missing | Install Git for Windows, or set `TROVE_BASH` to a `bash.exe` path. |
| Playwright can't find a browser | Run `pnpm --filter @trove/web exec playwright install chromium`. |

## 7. Devcontainer (later)

`.devcontainer/devcontainer.json` defines an Ubuntu 24.04 container with Node 24, Python 3.12, uv and Docker-in-Docker. With Docker Desktop installed, open the folder in VS Code and choose **Reopen in Container**. Inside it, `TROVE_SANDBOX=docker` is set, so the secure provider is always used.
