#!/bin/bash
# SYNTAX CHECK ONLY: no disk, no kernel, no guest, no images touched. Stops itself after 4 s.
echo "=== is 'avx2' a known CPU feature flag in this QEMU? ==="
qemu-system-x86_64 -cpu help 2>&1 | grep -i -o -w "avx2" | head -1
echo "=== does '-cpu max,-avx2' parse and start the CPU model? (expect exit 124 = still running when timeout stopped it) ==="
timeout 4 qemu-system-x86_64 -machine pc -cpu max,-avx2 -display none -monitor none -serial none -S -nodefaults > /tmp/cpu_syntax.out 2>&1
echo "exit code: $?"
cat /tmp/cpu_syntax.out | head -5
echo "=== negative control: a bogus flag should be rejected or warned ==="
timeout 4 qemu-system-x86_64 -machine pc -cpu max,-notarealflag -display none -monitor none -serial none -S -nodefaults 2>&1 | head -3
echo "exit code: ${PIPESTATUS[0]}"
