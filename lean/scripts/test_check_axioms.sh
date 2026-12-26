#!/usr/bin/env bash
# Shows that scripts/CheckAxioms.lean fails on a file that nothing imports, and on a `sorry` or an axiom
# in any kind of declaration. Works in a copy of lean/, whose modules have to be built already.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# A copy of lean/ with the planted file. Each check has its own, so that both run side by side.
copy() {
  mkdir -p "$1/.lake"
  cp -R Trajectories Trajectories.lean scripts lakefile.toml lake-manifest.json lean-toolchain "$1"
  cp -R .lake/build "$1/.lake/build"
  ln -s "$PWD/.lake/packages" "$1/.lake/packages"
  cat > "$1/Trajectories/Bypass.lean" <<'LEAN'
def Trajectories.bypassDef : Nat := sorry
instance Trajectories.bypassInstance : Inhabited (Fin 0) := sorry
private theorem Trajectories.bypassPrivate : 1 = 2 := sorry
axiom Trajectories.bypassAxiom : 1 = 2
LEAN
}
copy "$work/stray"
copy "$work/imported"
(
  cd "$work/imported"
  echo "import Trajectories.Bypass" >> Trajectories.lean
  lake build > build.txt 2>&1 || { cat build.txt; exit 1; }
)

# Runs the check, which has to fail and say each of these.
refuses() {
  if lake env lean scripts/CheckAxioms.lean > check.txt 2>&1; then
    echo "::error::CheckAxioms.lean accepted: $*" >&2
    exit 1
  fi
  for text in "$@"; do
    grep -qF -- "$text" check.txt || { cat check.txt; echo "::error::CheckAxioms.lean did not say: $text" >&2; exit 1; }
  done
  echo "refused: $*"
}

(cd "$work/stray" && refuses "does not import: [Trajectories/Bypass.lean]") &
stray=$!
(cd "$work/imported" && refuses "Trajectories.bypassDef depends on [sorryAx]" "Trajectories.bypassInstance depends on [sorryAx]" \
  "Trajectories.bypassPrivate depends on [sorryAx]" "Trajectories.bypassAxiom depends on [Trajectories.bypassAxiom]") &
imported=$!
failed=0
wait "$stray" || failed=1
wait "$imported" || failed=1
exit "$failed"
