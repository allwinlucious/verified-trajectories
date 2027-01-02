#!/usr/bin/env bash
# Unpacks an archive of the sources on two clean Linux systems and runs there, from the archive alone and as an ordinary
# user, what README.md and docs/ tell a new user. To run before a release; docs/reproduce.md says what it covers and how long it takes.
#     git archive --prefix=verified-trajectories/ -o build/sources.tar.gz HEAD
#     packaging/check_archive.sh build/sources.tar.gz [system, default debian and fedora]
# Each system is a container with a Docker of its own (hence --privileged), so nothing on this machine can stand in for
# what the archive lacks. The logs are in build/check_archive/. Everything else goes away at the end, but for
# kernel modules that a system's Docker loads on the host.
set -euo pipefail
archive=$(realpath "${1:?no archive}"); shift
cd "$(dirname "$0")/.."
# In this order. Those with a `-` get no network.
# The library and the programs come before the tests, which skip what is not built.
steps="demo library -usage call check-demos -check-demos crates proofs built-tests tests -limits package lean-download -lean"

system=
image=
trap '[ -z "$system" ] || docker rm -f -v "$system" > /dev/null || true
  [ -z "$image" ] || docker image rm "$image" > /dev/null || true' EXIT
failed=0
[ $# -gt 0 ] || set -- debian fedora
for name; do
  case $name in debian) base=debian:13-slim ;; fedora) base=fedora:43 ;; *) echo "no system $name" >&2; exit 2 ;; esac
  logs=build/check_archive/$name
  mkdir -p "$logs"
  tag=motion-check-archive-$name-$$
  docker build -q --platform linux/amd64 --build-arg BASE="$base" -t "$tag" packaging/check_archive > /dev/null
  image=$tag
  system=$(docker run -d --init --privileged --platform linux/amd64 -v /var/lib/docker -v /lib/modules:/lib/modules:ro "$image")
  docker cp -q "$archive" "$system:/sources.tar.gz"
  inside() { docker exec -u user -w /home/user "$system" "$@"; }
  inside tar -xzf /sources.tar.gz
  started() {
    for _ in {1..60}; do
      if inside docker info > /dev/null 2>&1; then return 0; fi
      sleep 1
    done
    docker logs --tail 30 "$system" >&2
    return 1
  }
  started
  for step in $steps; do
    network=bridge
    # Restarted, since Docker can wait for a quarter of an hour on a connection that it had when the network went.
    [ "${step#-}" = "$step" ] || { network=; docker network disconnect bridge "$system"; docker restart "$system" > /dev/null; started; }
    start=$SECONDS result=passed
    inside bash -c 'exec */packaging/check_archive/inside.sh "$1"' - "${step#-}" > "$logs/$step.txt" 2>&1 || { result=FAILED; failed=1; }
    echo "$name $step: $result, $(((SECONDS - start + 59) / 60)) min"
    [ -n "$network" ] || docker network connect bridge "$system"
  done
  docker rm -f -v "$system" > /dev/null
  system=
  docker image rm "$image" > /dev/null
  image=
done
exit $failed
