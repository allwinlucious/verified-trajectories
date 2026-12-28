apt-get update -q >/dev/null 2>&1; apt-get install -y -q --no-install-recommends valgrind=1:3.22.0-0ubuntu3 >/dev/null 2>&1
for n in lib twice; do mkdir -p /tmp/$n; cp /s/$n/motion_shared /tmp/$n/libmotion.so; cp -r /work/include /tmp/$n/include; done
cd /work
python3 tools/library_speed.py guard /tmp/lib /tmp/lib --rounds 2 > /tmp/a; echo "same: $?"; sed -n 3p /tmp/a
python3 tools/library_speed.py guard /tmp/twice /tmp/twice --rounds 2 --slower-on-purpose > /tmp/b; echo "extra solve, against itself, with the label: $?"; sed -n 3p /tmp/b; grep -c "over the limit\*\*" /tmp/b
