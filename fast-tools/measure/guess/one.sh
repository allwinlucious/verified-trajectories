docker run --rm -v $PWD:/work:ro -v $S:/s:ro -v $S/lib:/r:ro -v $S/before:/b:ro verified-trajectories-rattle python3 /s/one.py
