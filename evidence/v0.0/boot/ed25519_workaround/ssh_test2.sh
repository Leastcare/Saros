#!/bin/bash
# SSH connectivity test against the ed25519-only working guest. Writes logs; refuses to overwrite.
L=$HOME/logs
for f in ssh_test_attempt2_verbose.log ssh_uname_over_ssh.txt ssh_sshd_check.txt; do
  [ -e $L/$f ] && { echo "ABORT: $f exists"; exit 70; }
done
OPTS=(-p 2222 -i $HOME/.ssh/id_ed25519 -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=20 \
      -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=$L/known_hosts_qnx)
{
  echo "# date: $(date -Is)"
  echo "# command: ssh ${OPTS[*]} root@127.0.0.1 uname -a"
} > $L/ssh_uname_over_ssh.txt
ssh -v "${OPTS[@]}" root@127.0.0.1 'uname -a' > $L/ssh_uname_stdout.txt 2> $L/ssh_test_attempt2_verbose.log
RC=$?
echo "# ssh exit code: $RC" >> $L/ssh_uname_over_ssh.txt
echo "# stdout:" >> $L/ssh_uname_over_ssh.txt
cat $L/ssh_uname_stdout.txt >> $L/ssh_uname_over_ssh.txt
cat $L/ssh_uname_over_ssh.txt
echo "--- verbose tail ---"; tail -8 $L/ssh_test_attempt2_verbose.log
[ $RC -ne 0 ] && exit $RC
echo "--- guest side: id, sshd process ---"
{
  echo "# date: $(date -Is)"
  ssh "${OPTS[@]}" root@127.0.0.1 'id; hostname; pidin arg | grep sshd'
  echo "# exit: $?"
} 2>&1 | tee $L/ssh_sshd_check.txt
