#!/bin/bash
# errors of one file: errs.sh PREFIX FILE [LINES]
cd ~/pc-sessions/speed/design/rattle/fast
../../build/d/open.sh "$1" 4000 | cut -c1-700 | awk -v f="$2" '/^error/{p=0; b=$0; getline; while($0 !~ /-->/ && $0 !~ /^error/){b=b"\n"$0; if((getline)<=0)break} if(index($0,f)){p=1; print b}} p' | head -${3:-90}
