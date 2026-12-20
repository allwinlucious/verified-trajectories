# Ruckig at a pinned commit, built with the harness. Nothing of Ruckig is stored in this repository.
FROM debian:bookworm-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git g++ \
    && rm -rf /var/lib/apt/lists/*
ARG RUCKIG_COMMIT=4b30fdc917360740092b6a07baa263876d9ba15d
RUN git clone -q https://github.com/pantor/ruckig /ruckig && git -C /ruckig checkout -q "$RUCKIG_COMMIT"
COPY harness.cpp /src/harness.cpp
# The library's sources, without the optional cloud client.
RUN cd /ruckig/src/ruckig && g++ -std=c++17 -O2 -I /ruckig/include -o /usr/local/bin/ruckig-harness \
      /src/harness.cpp $(ls *.cpp | grep -v cloud_client) \
    && echo "$RUCKIG_COMMIT" > /RUCKIG_COMMIT

FROM debian:bookworm-slim
COPY --from=build /usr/local/bin/ruckig-harness /usr/local/bin/ruckig-harness
COPY --from=build /RUCKIG_COMMIT /RUCKIG_COMMIT
ENTRYPOINT ["ruckig-harness"]
