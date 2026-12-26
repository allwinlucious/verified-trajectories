# Headless MuJoCo (software rendering through EGL), Ruckig's Python package, Pinocchio (the delta robot) and the plotting
# tools for the demos. The two cmeel pins are the builds that Pinocchio 3.7.0 loads with.
FROM python:3.12-slim
# g++ and cmake: Ruckig publishes no Linux arm64 wheel, so pip compiles it there.
RUN apt-get update && apt-get install -y --no-install-recommends \
      libegl1 libgl1-mesa-dri libgles2 ffmpeg gifsicle git ca-certificates g++ cmake make \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir mujoco==4.2.0 ruckig==0.19.4 numpy==2.2.1 matplotlib==3.10.0 pillow==11.1.0 pin==3.7.0 cmeel-urdfdom==4.0.1 cmeel-tinyxml2==10.0.0
ENV MUJOCO_GL=egl PYOPENGL_PLATFORM=egl PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR=/tmp/matplotlib
WORKDIR /work
