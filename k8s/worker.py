"""Worker yang berperan sebagai satu VM: mengeksekusi task secara berurutan (space-shared, seperti CloudSim)."""
import json, os, sys, time


def burn(n):
    x = 0
    for _ in range(n):
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
    return x


# Barrier: runner membuat /barrier/go (hostPath, tidak lewat control-plane) setelah semua Pod Running
while not os.path.exists("/barrier/go"):
    time.sleep(0.01)
print(json.dumps({"start_at": time.time()}), flush=True)

if sys.argv[1] == "calibrate":
    # Iterasi per detik pada 1 core; beberapa Pod jalan serentak agar efek HT/turbo ikut terukur
    burn(2_000_000)  # pemanasan
    n, t0 = 30_000_000, time.time()
    burn(n)
    print(json.dumps({"ips": n / (time.time() - t0)}), flush=True)
    sys.exit()

iter_per_mi = float(os.environ["ITER_PER_MI"])
tasks = [line.split() for line in open(sys.argv[1]).read().split("\n") if line.strip()]
for task_id, length_mi in tasks:
    t0 = time.time()
    burn(int(int(length_mi) * iter_per_mi))
    print(json.dumps({"task": int(task_id), "start": t0, "end": time.time()}), flush=True)
