"""What the search says of the library's own time, for the cases of a file of judge."""
import subprocess, sys
lines = open(sys.argv[1]).read().splitlines()
for i, line in enumerate(lines):
    if "| library" in line:
        words = line.split(); time = float(words[words.index("library", words.index("|") + 3) + 1]); x = lines[i + 1].split()
        out = subprocess.run(["build/judge/gatewhy"], input="".join(f"{(time * (1 + e)).hex()} 1\n{' '.join(x[:9])}\n" for e in (0, 1e-13, 1e-12)), capture_output=True, text=True).stdout.splitlines()
        print(line[:110], *out, sep="\n      ")
