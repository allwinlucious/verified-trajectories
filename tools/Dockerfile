# Python for the tests and the animations.
FROM python:3.12-slim
# libgfortran for casadi's IPOPT (tools/blend_ocp.py).
RUN apt-get update && apt-get install -y --no-install-recommends libgfortran5 libgomp1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir numpy==2.2.1 matplotlib==3.10.0 pillow==11.1.0 scipy==1.15.1 casadi==3.6.7
