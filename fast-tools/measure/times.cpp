// times LIB.. -- FILE REPEATS: for each request (9 doubles, p v a P V A vm am jm) of FILE the least time of REPEATS calls in each library, taken in turn.
// Prints for each library the mean, the median, the 99th percentile and the slowest. With REPEATS 0 each is asked once, for a count of instructions.
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <vector>
using F = unsigned (*)(const void*, void*);
int main(int n, char** a) {
  std::vector<F> f; int k = 1;
  for (; strcmp(a[k], "--"); k++) { void* h = dlopen(a[k], RTLD_NOW); if (!h) { puts(dlerror()); return 1; } f.push_back((F)dlsym(h, "fast_plan")); }
  FILE* in = fopen(a[k + 1], "rb"); int reps = atoi(a[k + 2]);
  std::vector<double> x; double r[9]; while (fread(r, 8, 9, in) == 9) x.insert(x.end(), r, r + 9);
  size_t m = x.size() / 9; alignas(64) double q[16], o[64];
  std::vector<std::vector<double>> t(f.size(), std::vector<double>(m, 1e9));
  if (!reps) { for (size_t i = 0; i < m; i++) for (auto g : f) { memset(q, 0, sizeof q); memcpy(q + 1, &x[9 * i], 72); g(q, o); } return 0; }
  for (int z = 0; z < reps; z++) for (size_t i = 0; i < m; i++) for (size_t l = 0; l < f.size(); l++) {
    memset(q, 0, sizeof q); memcpy(q + 1, &x[9 * i], 72);
    auto s = std::chrono::steady_clock::now(); f[l](q, o); auto e = std::chrono::steady_clock::now();
    t[l][i] = std::min(t[l][i], std::chrono::duration<double, std::micro>(e - s).count());
  }
  for (size_t l = 0; l < f.size(); l++) { auto& y = t[l]; double s = 0; for (double v : y) s += v; std::sort(y.begin(), y.end());
    printf("  lib %zu: mean %.3f  median %.3f  99%% %.3f  most %.2f us\n", l, s / m, y[m / 2], y[m * 99 / 100], y[m - 1]); }
}
