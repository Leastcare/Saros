# started: 2026-12-13T11:31:50+00:00  vm=/home/agnib/qnxvm_v01 tag=step9_readme
# qemu: QEMU emulator version 8.2.2 (Debian 1:8.2.2+ds-0ubuntu1.20)
# accel: TCG (no KVM); cpu: max
# command: qemu-system-x86_64 -smp 2 --cpu max -m 1G -drive file=output/disk-qemu.vmdk,if=ide,id=drv0 -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22 -device virtio-net-pci,netdev=net0,mac=52:54:00:b8:cc:0f -pidfile /home/agnib/saros/runs/qemu_step9_readme.pid -display none -monitor none -kernel output/ifs.bin -chardev socket,id=ser0,path=/home/agnib/saros/runs/serial_step9_readme.sock,server=on,wait=off,logfile=/home/agnib/saros/runs/console_step9_readme.log -serial chardev:ser0 -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0
