"""Eksekusi nyata jadwal Hybrid (Results/schedules/*.csv) di cluster Kubernetes.

Tiap VM CloudSim menjadi satu Pod dengan CPU limit sebanding MIPS-nya, lalu mengeksekusi
task-task jatahnya secara berurutan. Metrik dihitung dengan rumus yang sama seperti Hybrid.java.

Pakai: python3 k8s/run_real.py [--scale 100] [--cpu-budget 6] [N_TASK ...]
"""
import argparse, csv, json, os, subprocess, sys, time
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "Results")
NS = "hybrid"
IMAGE = "hybrid-worker:4"
BARRIER = os.path.join(ROOT, "k8s", ".barrier")  # hostPath; k3s berjalan di host, jadi path sama di node
NUM_VMS = 10  # sama dengan Hybrid.NUM_VMS
COST_PER_SEC = 3.0  # sama dengan Hybrid.COST_PER_SEC


def kubectl(*args, stdin=None):
    for attempt in range(3):  # control-plane kind bisa timeout sesaat saat CPU penuh
        p = subprocess.run(["kubectl", "-n", NS, *args], input=stdin, text=True, capture_output=True)
        if p.returncode == 0 or "timed out" not in p.stderr:
            break
        time.sleep(5)
    if p.returncode:
        sys.exit(f"kubectl {' '.join(args[:2])} gagal: {p.stderr.strip()}")
    return p.stdout


def pod(name, cpu_milli, args, env=None, configmap=None):
    volumes = [{"name": "barrier", "hostPath": {"path": BARRIER, "type": "Directory"}}]
    mounts = [{"name": "barrier", "mountPath": "/barrier", "readOnly": True}]
    if configmap:
        volumes.append({"name": "tasks", "configMap": {"name": configmap}})
        mounts.append({"name": "tasks", "mountPath": "/tasks"})
    spec = {
        "apiVersion": "v1", "kind": "Pod",
        "metadata": {"name": name, "labels": {"app": "hybrid-vm"}},
        "spec": {
            "restartPolicy": "Never",
            "containers": [{
                "name": "vm", "image": IMAGE, "imagePullPolicy": "Never", "args": args,
                "env": [{"name": k, "value": str(v)} for k, v in (env or {}).items()],
                # requests == limits -> QoS Guaranteed, kecepatan VM dikunci lewat CFS quota
                "resources": {"requests": {"cpu": f"{cpu_milli}m", "memory": "64Mi"},
                              "limits": {"cpu": f"{cpu_milli}m", "memory": "64Mi"}},
                "volumeMounts": mounts,
            }],
            "volumes": volumes,
        },
    }
    kubectl("apply", "-f", "-", stdin=json.dumps(spec))


def wait_phase(names, phase, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        out = kubectl("get", "pods", "-l", "app=hybrid-vm", "-o",
                      "jsonpath={range .items[*]}{.metadata.name}={.status.phase} {end}")
        phases = dict(kv.split("=") for kv in out.split())
        if any(phases.get(n) == "Failed" for n in names):
            sys.exit(f"Pod gagal: {phases}")
        if all(phases.get(n) == phase for n in names):
            return
        time.sleep(2)
    sys.exit(f"Timeout menunggu pod {names}")


def cleanup():
    kubectl("delete", "pods,configmaps", "-l", "app=hybrid-vm", "--wait=true", "--ignore-not-found")


def start_together(names):
    """Barrier: tunggu semua Pod Running, lalu buat file go di folder bersama. Sinyal lewat hostPath,
    bukan kubectl exec, karena API server bisa lambat puluhan detik saat CPU penuh."""
    go = os.path.join(BARRIER, "go")
    wait_phase(names, "Running", 600)
    time.sleep(1)  # proses python di container sudah masuk loop polling
    open(go, "w").close()
    time.sleep(1)
    os.remove(go)  # Pod sudah melihatnya (polling 10 ms); siap untuk run berikutnya


def calibrate(cpu_budget):
    names = [f"calibrate-{i}" for i in range(max(1, round(cpu_budget)))]
    for n in names:
        pod(n, 1000, ["calibrate"])
    start_together(names)
    wait_phase(names, "Succeeded", 300)
    ips = [json.loads(kubectl("logs", n).splitlines()[-1])["ips"] for n in names]
    cleanup()
    return sum(ips) / len(ips)


def compute_metrics(records):
    """records: list of (vm, exec_s, finish_s). Rumus identik dengan Hybrid.calculateMetrics."""
    makespan = max(f for _, _, f in records)
    vm_active = [0.0] * NUM_VMS
    for vm, e, _ in records:
        vm_active[vm] += e
    total_exec = sum(vm_active)
    t_avg = total_exec / NUM_VMS
    return {
        "makespan": makespan,
        "throughput": len(records) / makespan,
        "doi": (max(vm_active) - min(vm_active)) / (t_avg + 1e-9),
        "cost": total_exec * COST_PER_SEC,
        "util": total_exec / (makespan * NUM_VMS + 1e-9) * 100.0,
    }


def run_schedule(n_task, algo, ips, scale, cpu_budget):
    rows = list(csv.DictReader(open(os.path.join(RESULTS, "schedules", f"{n_task}_{algo}.csv"))))
    mips = {int(r["vm"]): int(r["mips"]) for r in rows}
    # core per MIPS: VM tercepat <= 1 core (worker single-thread) dan total <= cpu_budget
    k = min(1.0 / max(mips.values()), cpu_budget / sum(mips.values()))
    # Task length L di VM ber-MIPS m harus selesai dalam L/m/scale detik pada k*m core
    iter_per_mi = ips * k / scale

    tasks = defaultdict(list)
    for r in rows:
        tasks[int(r["vm"])].append(f'{r["task"]} {r["length_mi"]}')
    cm = f"sched-{n_task}-{algo.lower()}"
    kubectl("create", "configmap", cm, *[f"--from-literal=vm-{v}={chr(10).join(t)}" for v, t in tasks.items()])
    kubectl("label", "configmap", cm, "app=hybrid-vm")

    names = [f"vm-{v}" for v in sorted(tasks)]
    expected = max(sum(int(t.split()[1]) for t in ts) / mips[v] for v, ts in tasks.items()) / scale
    for attempt in range(3):
        for v in sorted(tasks):
            pod(f"vm-{v}", max(1, round(k * mips[v] * 1000)), [f"/tasks/vm-{v}"], {"ITER_PER_MI": iter_per_mi}, cm)
        start_together(names)
        wait_phase(names, "Succeeded", expected * 3 + 120)

        logs = {v: [json.loads(l) for l in kubectl("logs", f"vm-{v}").splitlines()] for v in tasks}
        # Semua Pod berbagi kernel (jam sama); waktu mulai global = deteksi go paling awal
        start_at = min(ev[0]["start_at"] for ev in logs.values())
        late = max(ev[0]["start_at"] for ev in logs.values()) - start_at
        records = [(v, e["end"] - e["start"], e["end"] - start_at) for v, ev in logs.items() for e in ev[1:]]
        kubectl("delete", "pods", "-l", "app=hybrid-vm", "--wait=true")
        if late <= 1.0:
            break
        print(f"    ! VM terlambat mulai {late:.2f}s, run diulang", file=sys.stderr)
    else:
        sys.exit("Barrier gagal 3 kali; cluster terlalu lambat")
    cleanup()
    return compute_metrics(records), k


def load_cloudsim():
    out = {}
    path = os.path.join(RESULTS, "hasil_simulasi_hybrid.csv")
    for r in csv.DictReader(open(path)):
        out[(int(r["N_Task"]), "GA" if "GA" in r["Algoritma"] else "ACO")] = r
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("n_tasks", nargs="*", type=int, help="default: semua jadwal di Results/schedules")
    ap.add_argument("--scale", type=float, default=100.0, help="waktu nyata = waktu CloudSim / scale")
    ap.add_argument("--cpu-budget", type=float, default=3.0,
                    help="total core untuk semua VM (sisakan core fisik untuk control-plane)")
    a = ap.parse_args()

    os.makedirs(BARRIER, exist_ok=True)
    sys.stdout.reconfigure(line_buffering=True)  # progres tetap terlihat saat output dialihkan ke file
    if os.path.exists(os.path.join(BARRIER, "go")):
        os.remove(os.path.join(BARRIER, "go"))  # sisa run yang terhenti; Pod baru akan langsung mulai
    cloudsim = load_cloudsim()
    n_tasks = a.n_tasks or sorted({n for n, _ in cloudsim})
    kubectl("get", "ns")  # gagal cepat jika cluster tidak terjangkau
    subprocess.run(["kubectl", "create", "ns", NS], capture_output=True)
    cleanup()

    ips = calibrate(a.cpu_budget)
    print(f"Kalibrasi: {ips / 1e6:.1f} juta iterasi/detik per core | scale 1/{a.scale:g} | budget {a.cpu_budget} core")

    out_path = os.path.join(RESULTS, "hasil_real_k8s.csv")
    with open(out_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["N_Task", "Algoritma", "Scale", "Makespan_real_s", "Makespan_s", "Makespan_CloudSim_s",
                    "Deviasi_pct", "Throughput_tps", "Degree_of_Imbalance", "Total_Cost_USD",
                    "Resource_Utilization_pct", "Algo_Execution_Time_ms"])
        for n in n_tasks:
            for algo in ("GA", "ACO"):
                m, k = run_schedule(n, algo, ips, a.scale, a.cpu_budget)
                sim = cloudsim[(n, algo)]
                # Kembalikan ke skala CloudSim agar bisa dibandingkan langsung
                ms = m["makespan"] * a.scale
                dev = (ms - float(sim["Makespan_s"])) / float(sim["Makespan_s"]) * 100
                w.writerow([n, algo, a.scale, f'{m["makespan"]:.3f}', f"{ms:.2f}", sim["Makespan_s"],
                            f"{dev:.2f}", f'{m["throughput"] / a.scale:.4f}', f'{m["doi"]:.4f}',
                            f'{m["cost"] * a.scale:.2f}', f'{m["util"]:.2f}', sim["Algo_Execution_Time_ms"]])
                f.flush()
                print(f"[{n:>4} {algo:>3}] makespan nyata {m['makespan']:7.2f}s -> {ms:9.1f}s "
                      f"(CloudSim {float(sim['Makespan_s']):9.1f}s, {dev:+.1f}%) "
                      f"DoI {m['doi']:.3f} util {m['util']:.1f}%")
    print(f"Hasil: {out_path}")


if __name__ == "__main__":
    main()
