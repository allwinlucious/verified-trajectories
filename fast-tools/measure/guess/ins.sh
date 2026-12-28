apt-get update -q >/dev/null 2>&1; apt-get install -y -q --no-install-recommends valgrind=1:3.22.0-0ubuntu3 >/dev/null 2>&1; valgrind --version
cat > /tmp/r.sh <<'R'
n=$1; w=$2; s=$3; l=$4
r=$(LD_BIND_NOW=1 LD_LIBRARY_PATH=/tmp/$n valgrind --tool=callgrind --collect-atstart=no --callgrind-out-file=/dev/null /tmp/$n/x $w 1 $s $l 0 500 1 2>&1 >/tmp/$n/$w$s$l | grep -oP 'Collected : \K\d+')
c=$(python3 -c "import json;d=json.load(open('/tmp/$n/$w$s$l'));print(d['calls'],d['refused'])"); set -- $c
echo "$w $s $l $n per call $((r/$1)) refused $2"
R
for n in lib twice; do mkdir -p /tmp/$n; cp /s/$n/motion_shared /tmp/$n/libmotion.so; g++ -std=c++17 -O3 -DNDEBUG -DWITHOUT_RUCKIG -I/work/include /work/tools/library_speed.cpp /tmp/$n/libmotion.so -o /tmp/$n/x || exit 1; done
for w in plan; do for s in moving through; do for l in jerk nojerk; do for n in lib twice; do echo $n $w $s $l; done; done; done; done | xargs -P3 -L1 bash /tmp/r.sh | sort
