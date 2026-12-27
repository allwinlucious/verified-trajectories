# Reproduce everything

Everything runs in Docker, on Linux or macOS. CI runs the Lean proofs, the checkers' own tests and Ruckig against
the specs. It also builds and proves every Rattle crate and the library on pull requests and pushes to `main`, with a
checksum-pinned prebuilt compiler ([`rattle.yml`](../.github/workflows/rattle.yml)), and checks the answers of the
built library and of every binary. The six binaries that `tests/checks/check.py` judges get at least 2,000 cases there of each of nine kinds,
not the full case files. The proofs come first; then the wrong programs, the answers, the library and the packages are checked in jobs side
by side, and a last job, `rattle`, fails unless all of them passed. On a pull request, proofs whose inputs did not change come
from a cache ([what that rests on](trust.md#the-tools)).

## From an archive

Nothing here needs the history of the repository. One command makes an archive of the sources, and one unpacks it on two new systems, Debian and
Fedora, and runs there from the archive alone the README's demo and program, the tests, the library and its examples, the packages, the Lean proofs, the
crates of `rattle/` and the wrong programs that their contracts refuse:

```sh
mkdir -p build && git archive --prefix=verified-trajectories/ -o build/sources.tar.gz HEAD
packaging/check_archive.sh build/sources.tar.gz
```

It belongs before every release, and takes about three hours for both on 15 processors, most of it for downloads and proofs.

## The Lean proofs

```sh
cd lean
docker compose run --rm lean lake exe cache get      # Mathlib's prebuilt cache, ~5 GB, once
docker compose run --rm lean scripts/check_packages.sh                # the packages match lake-manifest.json and packages.sha256
docker compose run --rm lean lake build
docker compose run --rm lean lake env lean scripts/CheckAxioms.lean   # the axioms of every declaration
docker compose run --rm lean scripts/test_check_axioms.sh             # that check refuses a sorry, an axiom, a stray file
docker compose run --rm lean lake env lean scripts/Statements.lean    # the statements are those of lean/statements.txt
docker compose run --rm lean scripts/replay.sh                        # the kernel accepts the compiled modules again
docker compose run --rm --no-deps comparator                         # two kernels accept the main theorems, as Promises.lean states them
```

If the download stands still, stop it and run it again: it goes on from where it was. After an update of this repository,
`docker compose build` makes the images anew; `run` alone goes on with old ones of the same name.

[What CI checks about the proofs](#what-ci-checks-about-the-lean-proofs) says what each of these guarantees, and what it does not.

On macOS, Docker's file sharing can run out of file handles when Lean checks modules in parallel. Building them one
at a time first avoids it:

```sh
docker compose run --rm lean sh -c 'for f in $(find Trajectories -name "*.lean" | sort); do lake build $(echo ${f%.lean} | tr / .); done'
```

## What CI checks about the Lean proofs

[`.github/workflows/lean.yml`](../.github/workflows/lean.yml) builds [`lean/`](../lean/) and runs five gates. Each has
a test that plants faults and expects the gate to fail.

| Gate | It fails when | Faults its test plants |
|---|---|---|
| Statement lock, [`Statements.lean`](../lean/scripts/Statements.lean) | what a public theorem says, or a definition it rests on, differs from [`lean/statements.txt`](../lean/statements.txt) | [`test_statements.sh`](../lean/scripts/test_statements.sh): a stronger hypothesis; a changed definition under an unchanged theorem; a claim added or removed; a build that is out of date; a source that nothing imports; a second library in the project |
| Package check, [`check_packages.sh`](../lean/scripts/check_packages.sh) | a package is not at its recorded commit, has a changed or added file, or its compiled files differ from [`lean/packages.sha256`](../lean/packages.sha256) | [`test_packages.sh`](../lean/scripts/test_packages.sh): a compiled file with other bytes; a new compiled file; a changed source |
| Axiom check, [`CheckAxioms.lean`](../lean/scripts/CheckAxioms.lean) | a declaration uses `sorry` or an axiom beyond `propext`, `Classical.choice`, `Quot.sound` | [`test_check_axioms.sh`](../lean/scripts/test_check_axioms.sh): a `sorry`, an axiom, a source that nothing imports |
| Kernel replay, [`replay.sh`](../lean/scripts/replay.sh) | Lean's kernel refuses a declaration of a compiled `Trajectories` module | [`test_replay.sh`](../lean/scripts/test_replay.sh): a "proof" of `False` written into a compiled file past the kernel, in this library and in a second one; a source that was not compiled; a build that is out of date |
| Comparison, [`compare.sh`](../lean/scripts/compare.sh) | the library does not prove a statement of [`Promises.lean`](../lean/Promises.lean) word for word, a definition differs from the one written there, a proof uses another axiom, one of two kernels refuses it, or the theorems of the file are not those that [`promises.txt`](../lean/promises.txt) names | [`test_compare.sh`](../lean/scripts/test_compare.sh): one more hypothesis; another name; another definition under the same theorem; an axiom; a `sorry`; a "proof" of `False` past the kernel; a definition in `Promises.lean` that nothing compares; a theorem missing from it, and one that is not in the list |

The commands are [above](#the-lean-proofs).

### The statement lock

`lean/statements.txt` holds, read from the compiled environment and not from the source text:

- every public theorem of the `Trajectories` modules, and every public definition whose type is a proposition;
- every `Trajectories` definition, structure and inductive type that these statements rest on, directly or through
  one another, with bodies and fields; and the statements of the lemmas that those bodies use;
- for each, a SHA-256 of the exact term, and the term as Lean prints it. The printed text leaves out proofs inside
  terms and most implicit and instance arguments; the hash covers them;
- the toolchain, the commits and addresses of the packages, and `lakefile.toml`.

A change of any of these fails CI until the file is rewritten, so it appears in the pull request's diff. To rewrite it,
in `lean/` after `lake build`:

```
docker compose run --rm -e LEAN_STATEMENTS=update lean lake env lean scripts/Statements.lean
```

If the theorem or definition also stands in [`Promises.lean`](../lean/Promises.lean), change it there as well.

The script also fails if a module is imported that is not `Trajectories`, the toolchain's or a listed package's, so
that nothing outside the reach of the other gates can stand under a statement.

**It guarantees** that no statement changes without the record changing with it.

**It does not guarantee:**

- that a statement is the right one, matches `spec/motion.md`, or has hypotheses that can be met. Somebody has to read the diff;
  the gate only makes sure there is one. Nothing stops a weaker statement from being recorded.
- anything against an author who sets out to fool it. It is Lean code in this repository that runs on modules of this
  repository, and a change may edit the script, the record or the workflow too; review those alike.
- a record of what no public claim rests on: proofs, unused definitions and unused private lemmas.
- the text of definitions from Lean, Mathlib and other packages. Their commits and compiled bytes are pinned, so a
  change shows as a changed pin, not as a changed definition.
- anything about the Rattle contracts, which [`tools/statements.py`](../tools/statements.py) locks, or the
  agreement between the two.

It can also fail when nothing changed in meaning, for example when Lean names or elaborates a helper in another way.
Read the diff and record it.

### The package check

`lake exe cache get` downloads Mathlib's compiled files, several gigabytes, and nothing checks their hashes on the
way. `lake build` then runs code from them: tactics, elaborators, initializers. So `check_packages.sh` runs in between.
It reads the files and loads none of them:

- each package of `lake-manifest.json` is at its commit, and `git status` finds no file changed or added;
- one SHA-256 over the compiled files (`.olean`, `.ir` and any other file under `.lake/build/lib` that is not one of
  Lake's `.trace` and `.hash` notes, an editor's `.ilean`, or a file under `mathlib/.lake/build/lib/lean/Cache/`) is
  the one in `lean/packages.sha256`.

After a change of a package or of the toolchain, run `scripts/check_packages.sh update` on a fresh
`lake exe cache get`.

**It guarantees** that CI builds on the same package files as those the record was made from.

**It does not guarantee** that those files were built from the pinned sources, or are harmless: they are trusted as
they were when recorded. It does not hash anything under `mathlib/.lake/build/lib/lean/Cache/`, the compiled files
of Mathlib's `Cache` tool that `lake exe cache` builds for itself; no module here imports `Cache`. It also does not
look at JavaScript for the editor, and it cannot help if `lake exe cache get` or the unpacking program is at fault:
both come from the pinned sources and toolchain.

### The kernel replay

`replay.sh` runs `leanchecker`, which every Lean toolchain from 4.28 on contains (it was `lean4checker` before), so
it has the repository's Lean version. It reads the compiled files and gives each declaration of the `Trajectories`
modules to the kernel again, without the elaborator or any tactic. It runs one process for each module, as one process
for all of them needs about 9 GB. It fails if the project has compiled a module under another name, which would not be
replayed, or if the root `Trajectories.lean` holds anything but imports, as `leanchecker` cannot be asked for it alone.

**It guarantees** that the compiled declarations of those modules type-check in the kernel, also ones that a
metaprogram, the option `debug.skipKernelTC` or a changed file put there without a check.

**It does not guarantee:**

- anything against a bug in the kernel. It is the same kernel as in the build, run again, not a second
  implementation; its own documentation calls it "not an external verifier". A second one checks the main theorems
  ([below](#the-comparison-with-promiseslean)).
- that what the modules import is sound. The packages are taken as their compiled files say. `replay.sh --fresh`
  replays those too; CI does so only on a manual run with `fresh_replay` ticked.
- anything about `unsafe` and `partial` definitions, which it skips. No theorem can use them.
- anything about axioms, which it accepts (the axiom check refuses them), or about which statements are proved (the
  statement lock does that).

### The comparison with `Promises.lean`

[`lean/Promises.lean`](../lean/Promises.lean) is the file to read for what is proved. It has the 32 main theorems
without proofs, one for each promise of [`spec/motion.md`](../spec/motion.md) that is proved in Lean and two for corners
([`docs/blends.md`](blends.md)), with every definition that they rest on, about 1,000 lines in all. It imports Mathlib and nothing of the
library. `lake comparator`, a part of Lean since 4.35, compiles that file and then the library, in a sandbox, writes both to
text files, and compares the statements and each definition under them. Then it gives the library's proofs of these theorems,
with everything from Mathlib that they use, to Lean's kernel and to [nanoda](https://github.com/ammkrn/nanoda_lib), a kernel
written separately in Rust. The toolchain contains both. `docker compose run --rm comparator` needs nothing before it: the
service `packages`, in a container with Docker's default protections, first downloads the packages and runs the package check. If
that fails, `docker compose logs packages` says why. [`promises.txt`](../lean/promises.txt) names the theorems, so that none can drop
out of the file unseen.

**It guarantees**, for these theorems, that the library proves what stands in the file, with `propext`, `Classical.choice` and
`Quot.sound` only, and that a fault in one of the two kernels alone cannot let a wrong proof through.

**It adds** to the other gates the second kernel, the check of what the proofs use from Mathlib, and a file that somebody can
read. The other gates stay, as each covers what this one does not: the statement lock and the axiom check cover every public
theorem, the kernel replay every declaration of the library, and `replay.sh --fresh` all of Mathlib that is imported.

**It does not guarantee:**

- anything about the Rattle programs, their contracts or the binary. It is about real numbers only. That a contract says
  the same as a theorem here is [argued in prose](lean-to-antt.md).
- that the statements are the right ones, or that none is missing. Left out are cases of the theorems in the file (equal limits in
  both directions with their own formulas) and what `docs/blends.md` states with a jerk limit.
- the meaning of Mathlib's definitions, such as the integral. The same compiled Mathlib is under the file and under the
  library.
- anything against a fault that both kernels share, or in the program that compares.

A proof inside a definition is written as `omitted` in the file, or as its own proof, and only its statement is compared. Lean
names such proofs after the definition that needs them first in a module.
[`PromiseHelpers.lean`](../lean/scripts/PromiseHelpers.lean) gives them the library's names. So the gate can also fail when nothing
changed in meaning: a message about a name that ends in `_proof_1` or the like means that a definition was moved or added, and
that a heading of `Promises.lean` or the list in that file has to follow.

The packages in `lean/.lake` have to belong to root, as `docker compose run` leaves them: the sandbox cannot read another
user's files that only their owner may read.

An image of Lean 4.35 built before this gate has no `bwrap`: run `docker compose build` once. On Linux with AppArmor,
as on Ubuntu, the sandbox may need
`sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0` first.

### Downloads

The Lean jobs and [`lean/Dockerfile`](../lean/Dockerfile) fix what they fetch as follows.

| Download | Fixed by |
|---|---|
| Lean toolchain, with `leanchecker`, `lake comparator`, `nanoda` and the cache's unpacking program | SHA-256 of the release archive, checked before unpacking |
| `actions/checkout`, `actions/cache` | commit |
| Mathlib and the other packages' sources | commit, in [`lake-manifest.json`](../lean/lake-manifest.json); checked again by the package check |
| Mathlib's compiled files | no hash on the way; SHA-256 in `lean/packages.sha256`, checked before anything loads them |
| Debian base image (Dockerfile) | digest |
| Debian packages (Dockerfile), with `bwrap`, the sandbox of `lake comparator` | SHA-256 of the release files of a dated archive (snapshot.debian.org), which hold the hashes of all packages |
| The build of this project, restored from the Actions cache | **no hash.** Only a run on `main` writes it, and only the very same sources get it back |

The last line saves a build of about ten minutes. The statement lock and the kernel replay run on what is restored, so
a restored build cannot bring in a proof that the kernel refuses or a statement that is not recorded. It could differ
from what the sources would build; whoever can write the cache of `main` could make it do so.

### Time

The gates run in four jobs side by side: `statements` (with the package check's test), `axioms`, `replay` and `comparator`. Then
`build`, the check that `main` requires, passes only if all four did. Measured on a 4-processor x86-64 virtual machine
(Azure), in one run of all of them:

| Step | Time |
|---|---:|
| Fetch Mathlib's compiled files, check them, build the proofs | 9 min (3 min when the build is restored) |
| Statement lock, and its test with the package check's | 4.5 min + 7 min |
| Axiom check, and its test | 7.5 min + 16 min |
| Kernel replay, and its test | 3 min + 0.5 min |
| `replay.sh --fresh`, on a manual run only | 44 min, about 2 GB of memory |

So the slowest job, the axiom check's, took about 33 minutes there. That machine is slower than GitHub's runners seem to
be (the whole workflow without these gates took 11 to 19 minutes on GitHub).

`docker compose run --rm comparator`, with the 32 theorems, was measured on a PC with 4 of its processors, on a checkout without
`lean/.lake` and with the image already built: 8 min 11 s in all. Of these, 4 min 51 s fetch, unpack and check the packages, which
depends on the network and takes up to 0.8 GB of memory, and 3 min 9 s are the comparison itself, with up to 2.1 GB (2.5 GB with the
file cache). `lean/.lake` then has 7.3 GB. The gate's test took about 2 min with 3 processors.

## The tests

```sh
docker compose build py ruckig   # first: some versions of Compose print a build that `run` starts to the output, here into the files
docker compose run --rm -T py python -m unittest discover -s tests/unit -p 'test_*.py'

# Ruckig against the spec
mkdir -p build
docker compose run --rm -T py python tests/checks/cases.py velocity > build/cases.txt
docker compose run --rm -T ruckig < build/cases.txt > build/ruckig.txt
docker compose run --rm -T py python tests/checks/check.py velocity build/cases.txt build/ruckig.txt --oracle
for p in position scurve; do
  docker compose run --rm -T py python tests/checks/cases.py $p > build/cases_$p.txt
  docker compose run --rm -T ruckig < build/cases_$p.txt > build/ruckig_$p.txt
  docker compose run --rm -T py python tests/checks/check.py $p build/cases_$p.txt build/ruckig_$p.txt --oracle
done
docker compose run --rm -T py python tests/checks/cases.py position_jerk > build/cases_pjerk.txt
docker compose run --rm -T ruckig < build/cases_pjerk.txt > build/ruckig_pjerk.txt
docker compose run --rm -T py python tests/checks/check.py position_jerk build/cases_pjerk.txt build/ruckig_pjerk.txt --oracle
docker compose run --rm -T py python tests/checks/cases.py brake > build/cases_brake.txt
docker compose run --rm -T ruckig < build/cases_brake.txt > build/ruckig_brake.txt
docker compose run --rm -T py python tests/checks/check.py brake build/cases_brake.txt build/ruckig_brake.txt --oracle --strict
```

The other problems (`velocity_state`, `position_state`, `position_jerk_state`, `position_jerk_general`, `sync`)
follow the same pattern; the exact commands are the steps of
[`spec-tests.yml`](../.github/workflows/spec-tests.yml).

The stress tests (`tests/random/stress*.py`) start programs themselves, so they need Ruckig's test program as a file. Without `--ruckig` they run too and
leave out the comparison. With the crates built ([below](#the-rattle-binaries)):

```sh
docker compose build ruckig
mkdir -p build/stress && id=$(docker create verified-trajectories-ruckig)
docker cp "$id:/usr/local/bin/ruckig-harness" build/stress/ && docker rm "$id"
docker compose run --rm rattle python3 tests/random/stress.py position_jerk_general \
  rattle/bazel-bin/position_jerk_general/position_jerk_general_cli --ruckig build/stress/ruckig-harness
```

Without the library and the programs, the first command of this section skips the tests that ask them. With both built, and Ruckig's program from the block above, this runs those tests:

```sh
docker compose run --rm rattle bash -c 'for p in rattle/bazel-bin/*/*_cli; do install -D -m 755 "$p" "build/bins/$(basename "$p" _cli)"; done'
docker compose -f examples/docker-compose.yml build demo   # it has a C compiler and numpy
docker compose -f examples/docker-compose.yml run --rm -T demo sh -c 'cd tests/unit && python -m unittest \
  test_library_interface test_joint_modes_checker test_stress_replan test_found_rows test_text_programs'
```

`tests/random/stress_replan.py arrive` takes another program, [`loop.cpp`](../tests/ruckig/loop.cpp); its first lines say how to build it.

## Figures

```sh
examples/run.sh front-page                                      # the two figures of docs/math.md on the fastest move, and the rail's
docker compose run --rm py python tools/benchmark.py front-page # the speed figure of docs/performance.md, from docs/data/benchmark-native.json
docker compose run --rm py python tools/benchmark.py animate
examples/blender/run.sh humanoid final 1800 128                 # the README's four loops, joined by examples/blender/join.py; needs Blender
examples/blender/run.sh arm final 1800 128
examples/blender/run.sh hand final 1800 128
examples/blender/run.sh delta final 1800 128
docker compose run --rm py python tools/benchmark.py ruckig     # from docs/data/ruckig-range.json
```

Each figure command writes a light and a dark version, which the docs embed for GitHub's light and dark pages.
The scripts behind the numbers on blends are [in git history](blends.md#what-is-computed-only).

## The Rattle binaries

Rattle runs on x86-64 Linux only. The quick way to get its compiler is the prebuilt one that CI downloads too, pinned by
SHA-256: [`tools/fetch_rattle.sh`](../tools/fetch_rattle.sh) puts it and Rattle's sources into `build/rattle-src`, and never replaces a compiler that is there. Building it yourself, which takes 3–6 hours and 32 GB
of memory, avoids trusting that download; [`tools/bootstrap_job.sh`](../tools/bootstrap_job.sh) does it on a remote
machine. With the compiler in `build/rattle-src/rattle/build/rattle`, the crates prove and build locally, also on Apple silicon under emulation
(the standard library once, about 15 minutes; then a crate in under a minute):

```sh
tools/fetch_rattle.sh
docker compose run --rm rattle sh -c 'cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //...'
```

The first command here is CI's check that no crate leaves out a proof. The others prove that the contracts refuse the wrong programs of
[`tests/attacks/`](../tests/attacks/README.md) and of `tests/refused/cycle_refused.sh`:

```sh
docker compose run --rm rattle .github/rattle_proofs.sh
export BUILD_OPTIONS=--local_resources=memory=5000
docker compose run --rm -e BUILD_OPTIONS rattle tests/attacks/run.sh
docker compose run --rm -e BUILD_OPTIONS rattle tests/refused/cycle_refused.sh
```

Several clones on one machine can share what they have built and proved, so that a new clone does not prove the standard
library again. This is off unless both parts are there: a folder outside the clones, and Bazel's options that use it.

```sh
export RATTLE_DISK_CACHE=$HOME/rattle-disk-cache   # the same for every clone; Docker mounts it as /disk-cache
docker compose run --rm rattle sh -c 'cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 \
  --disk_cache=/disk-cache //...'
```

Bazel takes a proof from there only if all of its inputs are the same, the compiler among them. Whoever can write to the
folder is trusted with every proof that comes from it, so nothing for a release is built with it: `packaging/release.py` does not read
it unless its option `--disk-cache` says so.

The folder starts at about 10 GB and grows with every change that is built. Bazel's own limit for it
(`--experimental_disk_cache_gc_max_size`) works only in a server that stays idle for 5 minutes, and here the server ends with the
container. So delete now and then what no build has used for two weeks, while none runs. What is missing is proved again.

The command cleans the folder that `RATTLE_DISK_CACHE` names, and does nothing while that is not set. Set it, in any
shell, to the folder that your builds used: `export RATTLE_DISK_CACHE=$HOME/rattle-disk-cache` if that is the one above.

```sh
RATTLE_DISK_CACHE="${RATTLE_DISK_CACHE:?set it to the folder that your builds used}" \
  docker compose run --rm rattle find /disk-cache -type f -mtime +14 -delete
```

On a remote x86-64 Linux host, [`tools/prove_job.sh`](../tools/prove_job.sh) proves and builds [`rattle/`](../rattle/) and runs `velocity_cli` on `cases.txt`.
It works in the folder that it is started in, and `OUT` is the absolute path of the folder for its results. With `HOST` set to the remote host,
this runs it in a new folder there. `COPYFILE_DISABLE=1` keeps the `._*` files of macOS out of the archive, which Rattle refuses:

```sh
mkdir -p build/job && docker compose run --rm -T py python tests/checks/cases.py velocity > build/job/cases.txt &&
cp build/rattle-src/rattle/build/rattle tools/prove_job.sh build/job/ &&
COPYFILE_DISABLE=1 tar -C rattle --exclude='./bazel-*' -cf build/job/crate.tar . &&
JOB=$(ssh "$HOST" mktemp -d /tmp/proof-job.XXXXXX) &&
scp build/job/cases.txt build/job/rattle build/job/prove_job.sh build/job/crate.tar "$HOST:$JOB/" &&
ssh "$HOST" "cd $JOB && OUT=$JOB/output bash prove_job.sh" &&
scp "$HOST:$JOB/output/results.txt" build/job/ &&
docker compose run --rm -T py python tests/checks/check.py velocity build/job/cases.txt build/job/results.txt --strict
```

Each run leaves its folder, `/tmp/proof-job.XXXXXX`, on the remote host, with what it downloaded and built,
and the programs and `prove.log` in its `output/`. In the shell of the run, where `JOB` still names it, this deletes it.
Bazel leaves folders there that nobody may write to, hence the `chmod`:

```sh
ssh "$HOST" "chmod -R u+w '$JOB' && rm -rf '$JOB'"
```

[`tests/checks/check_moving_axes_general.py`](../tests/checks/check_moving_axes_general.py) makes the cases for `moving_axes_general` (`cases`), checks its answers and how often it needs exact numbers (`check`) and compares the common
durations with Ruckig's (`sync`, `against`). [`tests/checks/check_fixed_duration_general.py`](../tests/checks/check_fixed_duration_general.py) does the first two for `fixed_duration_general`. [`tests/checks/check_moving_directional.py`](../tests/checks/check_moving_directional.py) makes the cases for joints with a limit for each direction (`cases`), writes the requests for one joint and for equal limits that its check compares with (`joints`, `equal`), and checks the answers (`check`). The [workflow](../.github/workflows/rattle.yml) has the commands.

[`tests/checks/check_library_limits.py`](../tests/checks/check_library_limits.py) checks infinite and zero limits through the shared library: it plans
4,080 requests and compares each answer with an exact model of the [spec](../spec/motion.md#promise-a-missing-limit-is-no-limit), follows motions
through the control loop, and changes targets and limits on the way:

```sh
docker compose run --rm -e MOTION_LIBRARY=/work/build/libmotion.so py python tests/checks/check_library_limits.py
```

### The text programs

In every solver crate, `src/main.rt` only parses text and prints results. It is outside the contracts. A row that does not
fit the format of its program ends the program with an error; `position_jerk_general` and
`position_jerk_directional` answer it with
`ErrorInvalidInput` instead. Each crate is
a proved library with that program (`NAME_cli`) over it.

Each program reads one case per line, skips empty lines and lines that start with `#`, and prints one row per case, which
starts with the name `id` of the case. These are the columns of four of them:

| Program | Reads | Prints |
|---|---|---|
| `velocity_cli` | `id fastest v0 vf a_max a_min 0`, or `id with_duration v0 vf a_max a_min t_f` | `id ok t a v_end`, with `v_end = v0 + a·t` in binary64; `id none 0 0 0` if the duration is not possible |
| `position_cli` | `id position D v_max a_max 0 t_f`, with 0 for `t_f` for the fastest motion, or `id jerk v0 vf a_max j_max 0` for a change of speed under a jerk limit | `id ok t r k end 0`: the duration, the length of each of the two ramps, their rate with the sign of a change of speed, and the end `k·r·(t − r)`, plus `v0` in a row `jerk`; `id none 0 0 0 0 0` if the duration is not possible |
| `position_jerk_cli` | `id position D v_max a_max j_max 0` | `id ok r h c k x_end 0 0`: the length of a jerk phase, of a hold and of the cruise, the jerk, and the end in binary64 |
| `multi_axis_cli` | `id together n` or `id straight n`, then `D v_max a_max j_max` for each of the `n` joints | `id ok n`, then `r h c k` for each joint |

For a refusal the name of the error stands in place of `ok`, and zeros in place of the numbers (a single one in `multi_axis_cli`).

## The measured figures

With the crates built, [`tools/readme_figures.sh`](../tools/readme_figures.sh) runs six of the fifteen binaries (not `position_jerk_directional`, `multi_axis`, `fixed_duration_general`, `fixed_duration_state`,
`moving_axes_general`, `durations`, `recovery`, `queries` or `unlimited`) on eight kinds of cases,
714,391 when the figures were last made, checks every answer strictly, the least durations included, and redraws the figure of the wiki's first page. It takes a few
minutes. The number of cases, the SHA-256 of each binary and the three moves of the figure are in
[`readme-figures.json`](data/readme-figures.json).

[`tools/ruckig_range.sh`](../tools/ruckig_range.sh) compares the same six binaries with Ruckig over their whole input
range ([results](performance.md#the-eight-binaries-over-their-whole-input-range)); [`tools/ruckig_replay.py`](../tools/ruckig_replay.py) then replays both
sides' end states exactly:

```sh
tools/ruckig_range.sh
docker compose -f examples/docker-compose.yml run --rm -T demo python tools/ruckig_replay.py
docker compose run --rm py python tools/benchmark.py ruckig
```

Speed is measured on native x86-64 Linux with [`tools/bench_job.sh`](../tools/bench_job.sh)
([results](performance.md)).

## Clean room

Each crate in `rattle/` (one Bazel package per phase: `velocity/`, `position/`, …) is written by an implementer who starts
fresh, without this project's history. The implementer gets the description of the problem, Rattle's documentation and the tools to check the work, and nothing about how
other libraries solve the problem. This is the brief, so anyone can see what was and wasn't given.

### What the implementer gets

- What the code has to do: [`spec/motion.md`](../spec/motion.md), with the contracts of the crates that it builds on
  (each crate's `specs/`, recorded in [`statements/`](../statements/)).
- How the answers are found, and why nothing is faster: [`docs/math.md`](math.md). There is no other description of the
  problem.
- [`CLAUDE.md`](../CLAUDE.md), the rules of this repository.
- Rattle's two guides, [`rattle`](../.claude/skills/rattle/SKILL.md) and [`antt`](../.claude/skills/antt/SKILL.md),
  and Rattle's own repository at the pinned commit, for its guide, reference and examples.
- A compiler built by [`tools/bootstrap_job.sh`](../tools/bootstrap_job.sh), and two ways to prove: the `rattle` Docker
  service, locally, or [`tools/prove_job.sh`](../tools/prove_job.sh) on a remote x86-64 Linux host.
- The case generator and the strict checker for its program, in [`tests/`](../tests/).

### What the implementer does not get

- Ruckig's source, or that of any other trajectory library. Ruckig is only run as a black box by the tests,
  after the code is written.
- The author of the first spec, who had read Ruckig's velocity code; that is why a fresh implementer writes
  the code.

### The brief

As the first crate got it. Each problem had a page of its own then, this one [`spec/velocity-1dof.md`](https://github.com/allwinlucious/verified-trajectories/blob/848d6b46/spec/velocity-1dof.md):

> Implement `spec/velocity-1dof.md` in Rattle, in a crate in `rattle/`: the functions `fastest` and
> `with_duration` with contracts that state the spec's phase 1 guarantees, proofs that Rattle checks, and
> the binary `velocity` of the section "The program, for tests". Work from the spec, Rattle's skills and
> Rattle's repository only; do not look at any other trajectory library. Build and prove with
> `jobs/prove_job.sh` on the remote host, and iterate until the build passes with no unproved modules and
> no axioms of your own. Then run the binary on `tests/cases.py`'s cases and check it with `tests/check.py
> --strict`. Where the spec is ambiguous or can't be proved as written, stop and report it rather than
> weakening a contract.

Later crates get the same brief with the promises that they have to meet and their own package and binary name. Several are written at once, each in
its own package of the one Bazel workspace in `rattle/`, so the standard library is proved once.
