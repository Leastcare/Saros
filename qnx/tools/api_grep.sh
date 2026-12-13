#!/bin/bash
# SAROS v0.1 step 2 (R2): locate QNX API declarations in the installed SDP 8.0 headers. Read-only.
# Usage: qnx/tools/api_grep.sh > evidence/v0.1/api_headers.txt
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
I=$QNX_TARGET/usr/include
echo "# QNX_TARGET=$QNX_TARGET"
echo "# include dir: $I"
show() { # header, regex
  local h=$1 re=$2
  echo; echo "## $h :: /$re/"
  grep -n -E "$re" "$I/$h" | head -12 | sed "s|^|$h:|"
}
show sys/neutrino.h '(^|[^_a-zA-Z])(ChannelCreate|ConnectAttach|MsgReceivePulse|ConnectDetach|ChannelDestroy)[[:space:]]*\('
show sys/neutrino.h 'define[[:space:]]+_NTO_SIDE_CHANNEL|define[[:space:]]+_NTO_CHF_PRIVATE|define[[:space:]]+_NTO_CHF_FIXED_PRIORITY'
show sys/neutrino.h 'define[[:space:]]+_PULSE_CODE_MINAVAIL|define[[:space:]]+_PULSE_CODE_MAXAVAIL'
show sys/neutrino.h 'struct[[:space:]]+_pulse[[:space:]]*\{'
show sys/siginfo.h 'define[[:space:]]+SIGEV_PULSE_INIT|define[[:space:]]+SIGEV_PULSE[[:space:]]|define[[:space:]]+SIGEV_PULSE_PRIO_INHERIT'
show time.h '(timer_create|timer_settime|timer_delete|clock_gettime)[[:space:]]*\('
show time.h 'define[[:space:]]+CLOCK_MONOTONIC'
show pthread.h '(pthread_setschedparam|pthread_getschedparam)[[:space:]]*\('
show sched.h 'define[[:space:]]+SCHED_FIFO|sched_get_priority_(max|min)[[:space:]]*\(|struct[[:space:]]+sched_param'
show sys/neutrino.h '(SchedSet|SchedGet)[[:space:]]*\('
show sys/socket.h '(^|[^a-z_])(socket|sendto|recvfrom|bind|setsockopt)[[:space:]]*\('
show sys/socket.h 'define[[:space:]]+MSG_DONTWAIT|define[[:space:]]+SOCK_DGRAM|define[[:space:]]+AF_INET[[:space:]]'
show fcntl.h 'define[[:space:]]+O_NONBLOCK|(^|[^a-z_])fcntl[[:space:]]*\('
show netinet/in.h 'struct[[:space:]]+sockaddr_in[[:space:]]*\{|define[[:space:]]+IPPROTO_UDP'
show arpa/inet.h 'inet_pton[[:space:]]*\('
echo; echo "## libsocket in target"
ls -l $QNX_TARGET/x86_64/lib/libsocket.so* $QNX_TARGET/x86_64/lib/libsocket.a 2>&1
echo; echo "## documented priority ceiling for unprivileged threads (procmgr ability)"
grep -n -E "PROCMGR_AID_PRIORITY" $I/sys/procmgr.h | head -3
