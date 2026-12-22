# Sourced by both trials with ROOT and OUT set.
RATTLE_SRC=${RATTLE_SRC:-"$ROOT/build/rattle-src"}
if [ ! -x "$RATTLE_SRC/rattle/build/rattle" ] || [ ! -f "$RATTLE_SRC/rattle/build/rattle" ]; then
    echo "Missing executable $RATTLE_SRC/rattle/build/rattle. Set RATTLE_SRC to the compiler checkout." >&2
    exit 1
fi

mkdir -p "$OUT"
WORKSPACE=$(mktemp -d "$OUT/workspace.XXXXXX")
trap 'rm -rf "$WORKSPACE"' EXIT
trap 'exit 1' INT TERM HUP
cp "$ROOT/rattle/.bazelversion" "$ROOT/rattle/MODULE.bazel" "$WORKSPACE/"
if ! grep -q 'bazel_dep(name = "rules_cc"' "$WORKSPACE/MODULE.bazel"; then
    printf '\nbazel_dep(name = "rules_cc", version = "0.2.18")\n' >> "$WORKSPACE/MODULE.bazel"
fi

# Wait for 15 quiet seconds on the shared Bazel cache.
wait_for_gap() {
    quiet=0
    while :; do
        names=$(docker ps --format '{{.Names}}') || exit 1
        case "$names" in
            *rattle-run*)
                quiet=0
                echo "waiting for another rattle-run container to finish..." >&2
                ;;
            *)
                if [ "$quiet" -ge 15 ]; then return; fi
                quiet=$((quiet + 3))
                ;;
        esac
        sleep 3
    done
}
