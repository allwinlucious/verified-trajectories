#!/usr/bin/env bash
# Builds and runs the same move, and the same control loops for one joint and for three, in Python, C++ and Rust, and checks that all
# three print the same numbers. Also checks the headers from C99, with tests/interfaces/motion_header.c,
# tests/interfaces/motion_controller_header.c and tests/interfaces/motion_joints_controller_header.c.
# Runs the numbered examples in Python and C++ and compares what they print with numbers.txt.
# Checks that the library notices changed floating-point settings, with tests/interfaces/float_settings.c and tests/interfaces/float_settings.rs.
# On x86-64 Linux with python3, gcc, g++, rustc and Eigen; the library is MOTION_LIBRARY, or build/libmotion.so. In Docker:
#     docker compose -f examples/docker-compose.yml run --rm library examples/library/run.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp "${MOTION_LIBRARY:-build/libmotion.so}" "$work/libmotion.so"
export MOTION_LIBRARY="$work/libmotion.so" LD_LIBRARY_PATH="$work" PYTHONPATH=python PYTHONDONTWRITEBYTECODE=1

for header in motion_header motion_controller_header motion_joints_controller_header; do
  gcc -std=c99 -Wall -Wextra -Wpedantic -Werror -Iinclude "tests/interfaces/$header.c" -L"$work" -lmotion -o "$work/c"
  "$work/c"
done

# Changed floating-point settings: every function in C, a program that -ffast-math starts with wrong ones, and Rust.
gcc -std=c99 -Wall -Wextra -Wpedantic -Werror -O2 -Iinclude tests/interfaces/float_settings.c -L"$work" -lmotion -lpthread -o "$work/c"
"$work/c"
gcc -std=c99 -Wall -Wextra -Wpedantic -Werror -O2 -ffast-math -DFAST_MATH -Iinclude tests/interfaces/float_settings.c -L"$work" -lmotion -lpthread -o "$work/c"
"$work/c"
rustc --edition 2021 -D warnings -L "$work" tests/interfaces/float_settings.rs -o "$work/rust"
"$work/rust"

# The numbered examples: Python and C++ print the same, and what numbers.txt says.
for source in examples/library/[0-9][0-9]_*.cpp; do
  name=$(basename "$source" .cpp)
  g++ -std=c++17 -Wall -Wextra -Wpedantic -Werror -Iinclude -isystem /usr/include/eigen3 "$source" -L"$work" -lmotion -o "$work/cpp"
  echo "== $name"
  "$work/cpp" | tee "$work/cpp.txt"
  [ "$name" = 11_vectors ] || python3 "examples/library/$name.py" | diff "$work/cpp.txt" - >&2 ||
    { echo "$name: Python (>) differs from C++ (<)" >&2; exit 1; }
done > "$work/numbers.txt"
diff examples/library/numbers.txt "$work/numbers.txt" || { echo "the numbered examples (>) print other numbers than numbers.txt (<)" >&2; exit 1; }
echo "numbered examples: the same in Python and C++, and as recorded"

# Example 10 with a joint that needs 10,000 s to get back to 1 m/s: it prints that error, not the rule about the start.
slow='{MOTION_TIME, MOTION_POSITION, {0, 2, 0}, {1, 0, 0}, {1, 0.0001, INFINITY}};'
{ echo '#include <cmath>'; sed "s|^    joints\[1\] = .*|    joints[1] = $slow|" examples/library/10_errors.cpp; } > "$work/slow.cpp"
g++ -std=c++17 -Wall -Wextra -Wpedantic -Werror -Iinclude "$work/slow.cpp" -L"$work" -lmotion -o "$work/cpp"
"$work/cpp" | tee "$work/cpp.txt"
grep -q "joint 1: .*7000 s" "$work/cpp.txt" || { echo "10_errors.cpp does not name the joint and the 7000 s" >&2; exit 1; }

# Prints the reason of a refusal, the jerk and the joints' own times.
python3 examples/library/reasons.py

# The structs that a Rust example declares, against the headers: the size, the fields and where each is. State is motion_state, JointsFlags is
# motion_joints_flags. The fields on the side of C are those of the header, so one that Rust leaves out is missed even where padding hides it.
layouts() {
  perl -0777 -e '
    ($lang, $_, $headers) = (shift, scalar <>, join "", <>); s|//[^\n]*||g; $headers =~ s|/\*.*?\*/||gs;
    $headers =~ s/#if defined\(__cplusplus\) && [^\n]*\n.*?#else\n(.*?)#endif\n/$1/gs;  # the fields as C has them
    while (/((?:#\[[^\]]*\]\s*)*)struct (\w+)\s*\{(.*?)\}/gs) {
      my ($attributes, $name, $body) = ($1, $2, $3);
      (my $c = "motion$name") =~ s/([A-Z])/_\l$1/g;
      $types .= ($attributes =~ /repr\(C\)/ ? "#[repr(C)] " : "") . "struct $name {$body}\n";
      $print .= $lang eq "c" ? "printf(\"$name %zu\\n\", sizeof($c));\n" : "println!(\"$name {}\", std::mem::size_of::<$name>());\n";
      my ($declared) = $headers =~ /struct (?:\w+ )?\{([^{}]*)\} $c;/;
      for my $field ($lang eq "c" ? $declared =~ /(\w+)\s*(?:\[[^\]]*\])?\s*[,;]/g : $body =~ /(\w+)\s*:/g) {
        $print .= $lang eq "c" ? "printf(\"$name.$field %zu\\n\", offsetof($c, $field));\n"
          : "{ let s = std::mem::MaybeUninit::<$name>::uninit(); let p = s.as_ptr();
               println!(\"$name.$field {}\", unsafe { std::ptr::addr_of!((*p).$field) } as usize - p as usize); }\n";
      }
    }
    print $lang eq "c" ? "#include <motion_joints_controller.h>\n#include <motion_queries.h>\n#include <stddef.h>\n#include <stdio.h>\nint main(void) {\n$print}\n"
      : "#![allow(dead_code)]\n${types}fn main() {\n$print}\n"' "$1" "$2" include/*.h
}

for name in move loop joints; do
  layouts c "examples/library/$name.rs" > "$work/layout.c" && gcc -std=c99 -Wall -Werror -Iinclude "$work/layout.c" -o "$work/c"
  layouts rust "examples/library/$name.rs" > "$work/layout.rs" && rustc --edition 2021 -D warnings "$work/layout.rs" -o "$work/rust"
  "$work/c" > "$work/c.txt"; "$work/rust" > "$work/rust.txt"
  [ -s "$work/c.txt" ] && diff "$work/c.txt" "$work/rust.txt" || { echo "$name.rs: a struct is not that of the header" >&2; exit 1; }
  g++ -std=c++17 -Wall -Werror -Iinclude "examples/library/$name.cpp" -L"$work" -lmotion -o "$work/cpp"
  rustc --edition 2021 -D warnings -L "$work" "examples/library/$name.rs" -o "$work/rust"
  python=$(python3 "examples/library/$name.py")
  cpp=$("$work/cpp")
  rust=$("$work/rust")
  python3 examples/library/check_output.py "$name" "$python" "$cpp" "$rust"
done

# The loop for three joints with motion.hpp: the same line as from C.
g++ -std=c++17 -Wall -Werror -Iinclude examples/library/joints_hpp.cpp -L"$work" -lmotion -o "$work/cpp"
hpp=$("$work/cpp")
[ "$hpp" = "$cpp" ] || { echo "joints_hpp.cpp differs from joints.cpp: $hpp" >&2; exit 1; }
echo "motion.hpp: the same"

# As many joints as a humanoid with two hands has.
gcc -std=c99 -Wall -Wextra -Wpedantic -Werror -Iinclude examples/library/joints_43.c -L"$work" -lmotion -o "$work/c"
"$work/c"
