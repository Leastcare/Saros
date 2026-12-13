# 06 — Environment Setup (this machine)

## This machine (checked 11 Dec 2026) [T]
- Windows. WSL2 with a distro named **Ubuntu** (stopped; version not yet checked).
- **No QNX SDP installed.** No QEMU on the Windows PATH.
- 7.3 GB RAM, 40 GB free on C:, CPU virtualization enabled.

## Official support [V/S]
- The QNX SDP 8.0 host supports Ubuntu 22.04 / 24.04 (24.04 added in 8.0.2) and Windows. ARM hosts and macOS are not supported.
- **WSL2 is not documented as supported** [U]. A third-party tutorial reports it working: https://dev.to/adedayoke/run-qnx-80-on-windows-with-wsl2-and-capture-your-first-kernel-trace-5ekg
- Under WSL2, QEMU has no KVM, so it runs in software emulation (slow, and timings are not real-time).

## Step by step (from the tutorial; steps 4–7 replayed by its author)
1. **Licence (do first):** in the browser, log in at qnx.com/getqnx (myQNX) and request the free QNX Everywhere non-commercial licence. In the License Manager, **accept and deploy** it. It may take up to 1 h to appear.
2. **WSL Ubuntu:** in PowerShell, `wsl -l -v`. In Ubuntu, `grep VERSION_ID /etc/os-release`; it must be 22.04 or 24.04. If not, `wsl --install -d Ubuntu-24.04`. Work in the Linux home directory, not `/mnt/c`. Check `echo $DISPLAY` shows `:0` (WSLg, needed for the installer GUI).
3. **SDP 8.0:**
   - Download the QNX Software Center **Linux** installer.
   - Copy it to `~` and run `chmod +x qnx-setup-*-linux.run && ./qnx-setup-*-linux.run` (no sudo).
   - Install QNX SDP 8.0 to `~/qnx800`. **Skip** the 20 GB Quick Start QEMU image package.
   - Check: `source ~/qnx800/qnxsdp-env.sh && which qcc mkqnximage traceprinter`.
4. **QEMU and SSH key:** `sudo apt install -y qemu-system-x86 bridge-utils`, then `ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519`.
5. **Build the image:**
   ```bash
   source ~/qnx800/qnxsdp-env.sh
   mkdir ~/qnxvm && cd ~/qnxvm
   mkqnximage --type=qemu --arch=x86_64 --ssh-ident=$HOME/.ssh/id_ed25519.pub --build
   cat >> local/snippets/ifs_env.custom <<'EOF'
   procmgr_symlink /system/bin/sshd-session /usr/libexec/sshd-session
   procmgr_symlink /system/bin/sshd-auth /usr/libexec/sshd-auth
   EOF
   cat >> local/snippets/system_files.custom <<'EOF'
   bin/sshd-auth=usr/libexec/sshd-auth
   EOF
   mkqnximage --build
   ```
   Warning: `--build` rebuilds `/data` and erases files there.
6. **Run with port forwarding.** Create `~/qnxvm/run.sh`:
   ```bash
   #!/bin/bash
   cd ~/qnxvm
   qemu-system-x86_64 -smp 2 --cpu max -m 1G \
     -drive file=output/disk-qemu.vmdk,if=ide,id=drv0 \
     -netdev user,id=net0,hostfwd=tcp::2222-:22 \
     -device virtio-net-pci,netdev=net0,mac=52:54:00:ff:98:86 \
     -pidfile output/qemu.pid -nographic -kernel output/ifs.bin -serial mon:stdio \
     -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0
   ```
   For Demo Recorder, the guest must reach the host's UDP sim server. Under QEMU user networking, the host is `10.0.2.2` from the guest [I, standard QEMU]. No inbound forward is needed if `ctrl` sends to the host first and the sim replies to the source address.
7. **SSH:**
   - The stock sshd crashes (PAM). From the guest console, write `/data/home/root/sshd_nopam.conf` with `UsePAM no` and the other lines in the tutorial, then start `sshd -D -e -f ...`.
   - Test with `ssh -p 2222 root@localhost uname -a`; it should show `QNX ... 8.0.0 ... x86_64`. **Save this output to `evidence/uname.txt`.**
   - sshd does not survive a reboot; re-run the start script after each boot.
8. **Hello world gate:** `qcc -Vgcc_ntox86_64 -o hello hello.c`, then `scp -P 2222 hello root@localhost:/tmp/` and `ssh -p 2222 root@localhost /tmp/hello`.

## Host Python environment (in WSL Ubuntu)
```bash
python3 -m venv ~/drenv && source ~/drenv/bin/activate
pip install mujoco numpy lerobot mcap
```
Check the MuJoCo version is ≥ 3.1.3 for the Menagerie SO-101. LeRobot is large (it pulls PyTorch). If installing it is too slow, write the exporter against its documented API and install it once.

MuJoCo's viewer under WSLg: `python -m mujoco.viewer` should open a window [U]. Fallback: render frames offscreen to PNG/MP4 for the video.

## Resource limits
- 7.3 GB RAM: run one QEMU guest (1 GB) at a time, plus MuJoCo and Python. Avoid installing ROS 2.
- Disk: SDP uses about 3.5 GB on disk (6.4 GB listed).
