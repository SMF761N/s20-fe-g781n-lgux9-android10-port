#!/system/bin/sh
# print the last full java crash stack for a process name: jstack.sh <process>
N=$1
P=$(logcat -d -b crash | grep "Process: $N, PID" | tail -1 | sed -E 's/.*PID: ([0-9]+).*/\1/')
echo "== $N pid=$P"
logcat -d -b crash | grep -E " $P +$P E AndroidRuntime" | sed -E 's/.*AndroidRuntime: //' | head -45
