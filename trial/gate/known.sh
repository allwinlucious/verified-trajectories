#!/bin/bash
# known.sh TRIAL COUNT SEED KIND JOINTS ...: trial/judge/known.py, three rows at a time, each at most 55 s
cd "$(dirname "$0")/../.."; t=$1 c=$2 s=$3; shift 3
docker run --rm --cpus 3 --memory 4g -e ROW -e LIMIT -u "$(id -u):$(id -g)" -v "$PWD":/work -w /work speed-tools bash -c '
t=$1 c=$2 s=$3; shift 3; printf "%s\0" "$@" | xargs -0 -n 2 -P 3 bash -c "timeout ${LIMIT:-55} python3 trial/judge/known.py build/t/f_u4.so build/judge/$t.so $c $s \"\$0\" \"\$1\" 2>/tmp/e || echo \"stopped: \$0 \$1\"; cut -c1-700 /tmp/e | head -2 > /dev/null"' _ "$t" "$c" "$s" "$@"
