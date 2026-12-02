# Simulasi Algoritma Hybrid Cloud Task Scheduling (Kelompok 8 SOKA)

### Anggota
| Nama | NRP |
|---|---|
|Rizqi Akbar|5027241044|
|M. Farrel Rafli|5027241075|
|M. Abyan Ranuaji|5027241106|
|Yasykur Khalis J.M.|5027241112|
|M. Arkan Zahir|5027241120|

Proyek ini merupakan implementasi dan evaluasi komparatif algoritma penjadwalan komputasi awan *hybrid* berbasis **CloudSim 3.0.3**:
1. **Hybrid Max-Min + Ant Colony Optimization (ACO)** *(Kandidat Utama)*
2. **Hybrid Min-Min + Genetic Algorithm (GA)** *(Kandidat Pembanding)*

Pengujian dilakukan menggunakan dataset realistis **Google Cluster Jobs (GoCJ)** dengan variasi skala 100 hingga 1.000 tasks pada lingkungan komputasi awan heterogen (10 VM).

---

## 📌 Gambaran Umum Proyek

Dalam lingkungan komputasi awan heterogen, algoritma heuristik murni (*Max-Min* atau *Min-Min*) mengambil keputusan cepat secara deterministik namun mudah terjebak dalam ketidakseimbangan beban kerja (*load imbalance*). Sebaliknya, algoritma metaheuristik murni (*ACO* atau *GA*) memerlukan iterasi lambat karena dimulai dari inisialisasi populasi/feromon acak (*cold-start*).

Pendekatan **Hybrid (Heuristic-Metaheuristic)** menggabungkan keunggulan kedua metode:
- **Heuristik** menyediakan titik awal berkualitas tinggi (*heuristic seeding*).
- **Metaheuristik** melanjutkan pencarian global untuk mengoptimalkan alokasi beban kerja dan meminimalkan *makespan*.

---

## 📁 Struktur Berkas

```
SOKA/Hybrid/Code/
├── Hybrid.java           # Kode utama: simulasi CloudSim & kedua algoritma hybrid
├── pom.xml               # Konfigurasi Maven (Java 17, CloudSim 3.0.3, Gson, Commons-Math3)
├── Datasets/             # 10 berkas dataset GoCJ format JSON (100–1.000 task)
│   ├── GoCJ_Dataset_100.json
│   ├── ...
│   └── GoCJ_Dataset_1000.json
├── Results/              # Hasil keluaran otomatis simulasi batch CloudSim
│   ├── hasil_simulasi_hybrid.csv   # Data metrik mentah komparasi
│   └── ringkasan_simulasi.txt      # Laporan rekapitulasi komparasi
└── lib/
    └── cloudsim-3.0.3.jar          # Library inti CloudSim 3.0.3
```

---

## ⚙️ Mekanisme Algoritma Hybrid

### 1. Hybrid Max-Min + ACO (Kandidat Utama)
* **Tahap 1 (Heuristik Max-Min):**
  Menghitung waktu penyelesaian (*Completion Time* / $CT$) tiap tugas. Tugas dengan $CT$ terbesar dijadwalkan lebih awal ke VM tercepat untuk memaksimalkan paralelisasi tugas berat.
* **Tahap 2 (Guided Pheromone Seeding):**
  Rute alokasi hasil Max-Min diberi bonus jejak feromon awal:
  $$\tau_{ij}(0) = \tau_{\text{base}} + 2.0 = 3.0$$
* **Tahap 3 (Iterasi Koloni Semut ACO):**
  25 semut berjalan selama 50 siklus. Probabilitas semut memilih $VM_j$ untuk task $T_i$ dihitung dengan rumus:
  $$P_{ij} = \frac{[\tau_{ij}]^\alpha \cdot [\eta_{ij}]^\beta}{\sum_{k=1}^{m} [\tau_{ik}]^\alpha \cdot [\eta_{ik}]^\beta}, \quad \text{dengan } \eta_{ij} = \frac{1}{ET_{ij} + 10^{-6}}$$
* **Tahap 4 (Evaporasi & Elitist Update):**
  Feromon menguap sebesar $\rho = 0.2$ per iterasi, dan jalur dengan makespan terbaik global mendapat deposit tambahan:
  $$\Delta \tau = \frac{Q}{\text{Makespan}_{\text{best}}} \quad (Q = 100.0)$$

---

### 2. Hybrid Min-Min + GA (Kandidat Pembanding)
* **Tahap 1 (Heuristik Min-Min):**
  Secara deterministik memetakan tugas dengan $CT$ terkecil ke VM tercepat hingga seluruh tugas terjadwal.
* **Tahap 2 (Chromosome Seeding):**
  Jadwal hasil Min-Min disimpan sebagai **Kromosom ke-0 (Elit)**, sedangkan 29 kromosom lainnya dibangkitkan acak untuk membentuk populasi awal ($PopSize = 30$).
* **Tahap 3 (Evolusi Metaheuristik GA):**
  - **Fungsi Fitness:** $\text{Fitness} = \frac{1}{\text{Makespan}}$
  - **Seleksi:** *Tournament Selection* ($k = 3$)
  - **Crossover:** *Single-Point Crossover* ($P_c = 0.8$)
  - **Mutasi:** Mutasi acak alokasi VM ($P_m = 0.05$)
  - **Elitisme:** Solusi terbaik selalu dipertahankan ke generasi berikutnya selama 50 generasi.

---

## 🖥️ Lingkungan & Konfigurasi Simulasi

* **Simulator:** CloudSim 3.0.3 (Entity-based discrete event simulator)
* **Jumlah VM:** 10 Virtual Machines
* **Heterogenitas MIPS VM:** Tiers bertingkat (500, 1.000, 1.500, 2.000, dan 2.500 MIPS)
* **RAM / Bandwidth:** 2.048 MB / 10.000 Mbps
* **Biaya Pemrosesan:** `COST_PER_SEC = $3.0`
* **Dataset:** Google Cluster Jobs (GoCJ), 100 s.d. 1.000 tasks (15.000 – 900.000 MI)
* **Random Seed:** Dinamis menggunakan `SecureRandom.nextLong() ^ System.nanoTime()` agar kedua algoritma diuji pada spesifikasi VM yang identik.

---

## 📊 Hasil Pengujian & Rekapitulasi Data (GoCJ 100–1.000 Tasks)

Hasil eksekusi batch aktual dari berkas [`Results/ringkasan_simulasi.txt`](Results/ringkasan_simulasi.txt):

| N Tasks | Makespan GA | Makespan ACO ★ | Selisih Makespan | DoI GA | DoI ACO ★ | Util GA (%) | Util ACO ★ (%) | Cost (GA / ACO) | Algo Time (GA / ACO) |
|:-------:|:-----------:|:--------------:|:----------------:|:------:|:---------:|:-----------:|:--------------:|:---------------:|:--------------------:|
| **100** | 806,7 s | **754,9 s** | -51,8 s | 0,611 | **0,014** | 89,6% | **99,3%** | \$21.675 / \$22.499 | 22,1 ms / 53,6 ms |
| **200** | 1.863,4 s | **1.763,7 s** | -99,7 s | 0,448 | **0,013** | 90,6% | **99,5%** | \$50.671 / \$52.621 | 21,1 ms / 75,5 ms |
| **300** | 2.913,8 s | **2.773,0 s** | -140,8 s | 0,119 | **0,009** | 94,7% | **99,7%** | \$82.817 / \$82.908 | 21,9 ms / 132,1 ms |
| **400** | 3.459,8 s | **3.350,5 s** | -109,2 s | 0,207 | **0,006** | 95,3% | **99,8%** | \$98.877 / \$100.359 | 21,8 ms / 255,7 ms |
| **500** | 4.136,4 s | **3.943,0 s** | -193,4 s | 0,170 | **0,002** | 95,3% | **99,9%** | \$118.233 / \$118.188 | 27,0 ms / 218,5 ms |
| **600** | 6.039,4 s | **5.888,4 s** | -151,0 s | 0,214 | **0,005** | 94,7% | **99,8%** | \$171.538 / \$176.289 | 31,5 ms / 194,1 ms |
| **700** | 6.292,5 s | **6.037,5 s** | -255,1 s | 0,111 | **0,001** | 96,2% | **99,9%** | \$181.644 / \$181.021 | 51,4 ms / 245,8 ms |
| **800** | 7.031,1 s | **6.829,6 s** | -201,5 s | 0,070 | **0,002** | 97,0% | **99,9%** | \$204.572 / \$204.675 | 41,8 ms / 281,6 ms |
| **900** | 8.881,8 s | **8.579,9 s** | -301,9 s | 0,138 | **0,002** | 95,8% | **99,9%** | \$255.364 / \$257.189 | 46,2 ms / 305,6 ms |
| **1000** | 10.272,2 s | **9.979,7 s** | -292,5 s | 0,130 | **0,002** | 96,6% | **99,9%** | \$297.739 / \$299.124 | 57,5 ms / 359,3 ms |

---

## 📈 Kesimpulan Analisis

1. **Efisiensi Waktu (Makespan):**
   **Hybrid Max-Min + ACO** unggul di seluruh 10 skenario dataset, menghasilkan waktu penyelesaian total yang lebih singkat dibanding Min-Min + GA (penghematan mencapai 301,9 detik pada skala 900 task).
2. **Keseimbangan Beban (Degree of Imbalance):**
   ACO menghasilkan nilai DoI yang sangat mendekati 0 (**0,001 – 0,014**), membuktikan persebaran beban kerja yang merata di seluruh kapasitas VM.
3. **Pemanfaatan Resource (Utilization):**
   Tingkat utilisasi VM pada ACO mencapai **99,3% – 99,9%**, jauh lebih optimal dibanding GA (**89,6% – 97,0%**).
4. **Waktu Komputasi Algoritma:**
   Min-Min + GA memiliki waktu eksekusi algoritma lebih cepat (21,1 – 57,5 ms) dibandingkan ACO (53,6 – 359,3 ms). Namun, perbedaan waktu komputasi algoritma yang hanya sekitar ratusan milidetik ini terbayar lunas dengan efisiensi makespan cloud hingga ratusan detik.
5. **Validasi Eksekusi Nyata (Kubernetes):**
   Saat jadwal yang sama dieksekusi nyata di k3s, makespan **20–35% lebih lama** dari prediksi CloudSim (CPU throttling, perebutan core fisik, jitter OS). Keunggulan ACO menyempit: lebih cepat di **6 dari 10** dataset dengan selisih umumnya 2–6%. Jadwal ACO yang nyaris seimbang sempurna (DoI ≈ 0,002) menyebabkan semua VM selesai hampir bersamaan, sehingga perlambatan acak pada satu VM langsung memperpanjang makespan. Hasil ini berasal dari 1 kali run; perlu pengulangan untuk uji signifikansi. Rincian di bagian [Eksekusi Real-World di Kubernetes](#️-eksekusi-real-world-di-kubernetes).

---

## 🚀 Panduan Eksekusi

### Prasyarat
- **Java Development Kit (JDK):** Versi 17 atau lebih baru
- **Apache Maven:** Versi 3.8 atau lebih baru

### 1. Menjalankan Seluruh Dataset Sekaligus (Batch 100–1.000 Tasks)
```bash
mvn clean compile exec:java
```
Seluruh hasil pengujian akan otomatis dihitung dan disimpan di folder `Results/`:
- `Results/hasil_simulasi_hybrid.csv`
- `Results/ringkasan_simulasi.txt`

### 2. Menjalankan Dataset Tertentu
Anda dapat menentukan berkas dataset yang ingin diuji melalui argumen baris perintah:
```bash
# Menjalankan untuk dataset 500 task:
mvn -q exec:java "-Dexec.args=Datasets/GoCJ_Dataset_500.json"

# Menjalankan untuk dataset 100 task:
mvn -q exec:java "-Dexec.args=Datasets/GoCJ_Dataset_100.json"
```

> CloudSim 3.0.3 tidak tersedia di Maven Central. Jika `mvn` gagal me-resolve dependency, pasang jar lokal sekali:
> `mvn install:install-file -Dfile=lib/cloudsim-3.0.3.jar -DgroupId=org.cloudbus.cloudsim -DartifactId=cloudsim -Dversion=3.0.3 -Dpackaging=jar`

---

## ☸️ Eksekusi Real-World di Kubernetes

Selain disimulasikan di CloudSim, jadwal hasil kedua algoritma dieksekusi **nyata** di cluster Kubernetes (k3s, berjalan native di host):

| CloudSim | Kubernetes |
|---|---|
| VM 500–2500 MIPS | Pod `vm-<i>` dengan CPU limit sebanding MIPS (QoS Guaranteed) |
| Cloudlet `length_mi` | Beban CPU nyata sebanyak `length_mi` × iterasi terkalibrasi |
| `bindCloudletToVm` | Task dieksekusi berurutan di Pod VM sesuai jadwal (space-shared) |
| Makespan, DoI, utilisasi, biaya | Diukur dari timestamp nyata tiap task, rumus identik dengan `Hybrid.java` |

Alurnya: `Hybrid.java` menulis jadwal ke `Results/schedules/<N>_<GA|ACO>.csv` → `k8s/run_real.py` mengkalibrasi kecepatan CPU (beberapa Pod serentak, agar efek hyperthreading/turbo ikut terukur), membuat 10 Pod VM, memulai semuanya serentak (barrier berbasis jam Pod), lalu mengumpulkan timestamp tiap task. Waktu nyata diperkecil dengan faktor `--scale` (default 1/100) lalu dikembalikan ke skala CloudSim agar bisa dibandingkan langsung.

### Menjalankan
```bash
# 1. Cluster k3s dan image worker
sudo systemctl start k3s
sudo install -m 600 -o $USER /etc/rancher/k3s/k3s.yaml ~/.kube/k3s.yaml
export KUBECONFIG=~/.kube/k3s.yaml
docker build -t hybrid-worker:4 k8s/
docker save hybrid-worker:4 | sudo k3s ctr images import -

# 2. Bangkitkan jadwal (sekaligus hasil CloudSim pembanding)
mvn -q clean compile exec:java

# 3. Eksekusi nyata: semua dataset, atau sebagian (mis. 100 500)
python3 k8s/run_real.py
python3 k8s/run_real.py 100 500 --scale 100 --cpu-budget 3
```
Hasil: `Results/hasil_real_k8s.csv` (makespan nyata, makespan skala CloudSim, deviasi % terhadap CloudSim, DoI, utilisasi, biaya).

### Hasil Eksekusi Nyata (k3s, scale 1/100, 1 kali run)

Makespan dikembalikan ke skala CloudSim (waktu nyata × 100). Deviasi = selisih terhadap makespan CloudSim pada jadwal yang sama.

| N Tasks | Makespan GA | Makespan ACO | Lebih Cepat | Deviasi GA | Deviasi ACO | DoI GA | DoI ACO | Util GA (%) | Util ACO (%) |
|:-------:|:-----------:|:------------:|:-----------:|:----------:|:-----------:|:------:|:-------:|:-----------:|:------------:|
| **100** | 969,9 s | **947,3 s** | ACO | +20,2% | +25,5% | 0,661 | 0,234 | 84,2% | 90,2% |
| **200** | **2.249,9 s** | 2.310,0 s | GA | +20,7% | +31,0% | 0,510 | 0,236 | 86,7% | 89,8% |
| **300** | 3.821,7 s | **3.697,4 s** | ACO | +31,2% | +33,3% | 0,341 | 0,172 | 86,7% | 90,9% |
| **400** | **4.408,6 s** | 4.519,3 s | GA | +27,4% | +34,9% | 0,222 | 0,223 | 91,7% | 88,7% |
| **500** | **5.124,0 s** | 5.178,5 s | GA | +23,9% | +31,3% | 0,165 | 0,222 | 91,9% | 93,2% |
| **600** | 7.590,7 s | **7.243,3 s** | ACO | +25,7% | +23,0% | 0,277 | 0,091 | 90,7% | 95,8% |
| **700** | 7.982,6 s | **7.690,8 s** | ACO | +26,9% | +27,4% | 0,216 | 0,230 | 90,8% | 92,5% |
| **800** | 8.722,3 s | **8.554,0 s** | ACO | +24,1% | +25,2% | 0,167 | 0,244 | 90,8% | 94,6% |
| **900** | 11.508,1 s | **10.822,7 s** | ACO | +29,6% | +26,1% | 0,339 | 0,140 | 89,2% | 93,5% |
| **1000** | **12.659,7 s** | 13.021,8 s | GA | +23,2% | +30,5% | 0,297 | 0,328 | 91,1% | 90,5% |

### Batasan
- Cluster satu node di satu mesin fisik; heterogenitas VM ditiru lewat CPU limit (CFS quota), bukan hardware berbeda.
- kind di atas Docker Desktop tidak disarankan: container bertingkat di dalam VM membuat etcd timeout dan image gagal di-unpack.
- Matikan aplikasi berat (termasuk Docker Desktop setelah image di-import) selama run agar tidak mengganggu pengukuran.
- `--cpu-budget` sebaiknya ≤ jumlah core **fisik** dikurangi 1 (untuk control-plane). Jika melebihi, VM saling berebut core dan deviasi membesar.
- Overhead nyata (CFS throttling, noisy neighbor antar Pod, jitter OS) membuat makespan nyata lebih besar dari CloudSim. Selisih inilah yang diukur oleh kolom `Deviasi_pct`.
