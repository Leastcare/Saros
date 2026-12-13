#!/bin/bash
# Stage 7: base64-transfer ~/qnx-test/hello into the guest over the serial console, verify, run.
set -u
L=$HOME/logs
SRC=$HOME/qnx-test/hello
DST=/data/home/root/hello
B64=/data/home/root/hello.b64
for f in run_cmds2_transfer.txt run_cmds3_verify_run.txt run_batch2_transfer.log run_batch3_verify_run.log host_hello_hashes.txt; do
  [ -e $L/$f ] && { echo "ABORT: $f exists"; exit 95; }
done

# Host-side reference hashes
{
  echo "# host reference, $(date -Is)"
  echo "# file: $SRC  size: $(stat -c %s $SRC)"
  sha256sum $SRC; sha1sum $SRC; md5sum $SRC
  echo "# base64 of file, sha256:"
  base64 -w 76 $SRC | sha256sum
  echo "# base64 line count: $(base64 -w 76 $SRC | wc -l)"
} > $L/host_hello_hashes.txt
cat $L/host_hello_hashes.txt

# Build transfer commands: one 'echo' append per 76-char base64 line (charset A-Za-z0-9+/= is safe in single quotes)
{
  echo "rm -f $B64 $DST; : > $B64; echo started"
  base64 -w 76 $SRC | while IFS= read -r line; do echo "echo '$line' >> $B64"; done
  echo "wc -l $B64; ls -l $B64"
} > $L/run_cmds2_transfer.txt
echo "transfer commands: $(wc -l < $L/run_cmds2_transfer.txt)"

cat > $L/run_cmds3_verify_run.txt <<EOF
base64 -d $B64 > $DST; echo "base64 -d rc=\$?"
ls -l $DST
@30 openssl dgst -sha256 $DST; echo "openssl rc=\$?"
sha1sum $DST
md5sum $DST
chmod 755 $DST; ls -l $DST
$DST; echo "hello exit code=\$?"
uname -a
EOF

python3 - <<'PY' > /dev/null
PY
sed "s|^SOCK = .*|SOCK = \"$L/qnx_serial_run.sock\"|" $L/qnx_console.py > /tmp/qnx_console_run.py
echo "=== transfer ==="
python3 /tmp/qnx_console_run.py $L/run_batch2_transfer.log < $L/run_cmds2_transfer.txt | tail -12
