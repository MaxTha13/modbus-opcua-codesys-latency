import argparse
import glob
import os
import re
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import ScalarFormatter
from pcap_lib import extract, transactions, DEFAULT_TSHARK

parser = argparse.ArgumentParser()
parser.add_argument("--tshark", default=DEFAULT_TSHARK)
parser.add_argument("--warmup", type=int, default=100)
parser.add_argument("--dir", default="results")
args = parser.parse_args()

PORTS = {("plc", "modbus"): 502, ("plc", "opcua"): 4840,
         ("standalone", "modbus"): 1502, ("standalone", "opcua"): 14840}
PROTOCOLS = {"modbus": "Modbus TCP", "opcua": "OPC UA"}
SERVERS = {"plc": "CODESYS", "standalone": "автономна"}

rows = []
latencies = {}

for path in sorted(glob.glob(os.path.join(args.dir, "pcap", "*.pcapng"))):
    name = os.path.basename(path)
    plc = re.match(r"plc_T([\d.]+)_(modbus|opcua)_N(\d+)\.pcapng$", name)
    standalone = re.match(r"standalone_(modbus|opcua)_N(\d+)\.pcapng$", name)

    if plc:
        server = "plc"
        period = float(plc.group(1))
        protocol = plc.group(2)
        size = int(plc.group(3))
    elif standalone:
        server = "standalone"
        period = np.nan
        protocol = standalone.group(1)
        size = int(standalone.group(2))
    else:
        continue

    port = PORTS[(server, protocol)]
    data = transactions(extract(path, port, args.tshark), port)

    if len(data) <= args.warmup + 10:
        print("WARNING: too few transactions in", name, len(data))
        continue

    data = data[args.warmup:]
    values = np.array([item["latency_ms"] for item in data])
    latencies[(server, period, protocol, size)] = values

    rows.append({"impl": server, "period_ms": period, "protocol": protocol, "N": size, "n": len(values),
                 "median_ms": np.median(values),
                 "p95_ms": np.percentile(values, 95),
                 "p99_ms": np.percentile(values, 99),
                 "mean_ms": values.mean(),
                 "max_ms": values.max(),
                 "wire_bytes": int(np.median([item["wire_bytes"] for item in data])),
                 "payload_bytes": int(np.median([item["payload_bytes"] for item in data])),
                 "req_bytes": data[0]["req_len"],
                 "resp_bytes": data[0]["resp_len"]})

if not rows:
    raise SystemExit("no usable pcap files found")

table = pd.DataFrame(rows).sort_values(["impl", "protocol", "period_ms", "N"])
table.to_csv(os.path.join(args.dir, "metrics.csv"), index=False)

file = open(os.path.join(args.dir, "metrics.md"), "w", encoding="utf-8")
file.write("| Реалізація | Протокол | T, мс | N | n | Медіана, мс | Середнє, мс | p95, мс | p99, мс | Макс., мс | Трафік, байт/транз. (кадри) | Корисне навантаження, байт |\n")
file.write("|---|---|---|---|---|---|---|---|---|---|---|---|\n")
for row in table.itertuples():
    if np.isnan(row.period_ms):
        period = "—"
    else:
        period = f"{row.period_ms:g}"
    file.write(f"| {row.impl} | {row.protocol} | {period} | {row.N} | {row.n} | {row.median_ms:.2f} | {row.mean_ms:.2f} | {row.p95_ms:.2f} | {row.p99_ms:.2f} | {row.max_ms:.2f} | {row.wire_bytes} | {row.payload_bytes} |\n")
file.close()

print(table.round(2).to_string(index=False))


def draw(ax, values, label, **style):
    ax.step(np.sort(values), np.arange(1, len(values) + 1) / len(values), where="post", label=label, **style)


def format_axes(ax):
    for axis in (ax.xaxis, ax.yaxis):
        formatter = ScalarFormatter(useOffset=False)
        formatter.set_scientific(False)
        axis.set_major_formatter(formatter)


fig, axes = plt.subplots(2, 2, figsize=(11, 8), sharey=True)
for ax, number in zip(axes.flat, (1, 10, 50, 100)):
    limits = []
    for (server, period, protocol, size), values in latencies.items():
        if size != number or (server == "plc" and period != 10):
            continue

        label = f"{PROTOCOLS[protocol]}, {SERVERS[server]}"
        line = "--"
        color = "C3"
        if server == "plc":
            label += " (T=10 мс)"
            line = "-"
        if protocol == "modbus":
            color = "C0"

        draw(ax, values, label, ls=line, color=color)
        limits.append(np.percentile(values, 99.5))

    ax.set_title(f"N = {number}")
    ax.set_xlabel("Затримка, мс")
    ax.grid(alpha=.3)
    if limits:
        ax.set_xlim(0, max(limits) * 1.1)

axes[0, 0].set_ylabel("Частка вимірювань із затримкою ≤ x")
axes[1, 0].set_ylabel("Частка вимірювань із затримкою ≤ x")
for ax in axes.flat:
    format_axes(ax)
    if ax.lines:
        ax.legend(fontsize=7)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.text(0.5, 0.005, "Шкала по осі X обмежена 99,5-м перцентилем; максимальні значення наведено в таблиці.", ha="center", fontsize=8)
fig.savefig(os.path.join(args.dir, "fig_ecdf_by_N.png"), dpi=200)
plt.close(fig)

fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
for ax, current in zip(axes, ("modbus", "opcua")):
    for key, values in sorted(latencies.items(), key=str):
        server, period, protocol, size = key
        if server == "plc" and protocol == current and size == 50:
            draw(ax, values, f"T = {period:g} мс")

    ax.set_title(f"{PROTOCOLS[current]}, N = 50")
    ax.set_xlabel("Затримка, мс")
    ax.grid(alpha=.3)
    format_axes(ax)
    if ax.lines:
        ax.legend()
axes[0].set_ylabel("Частка вимірювань із затримкою ≤ x")
fig.tight_layout()
fig.savefig(os.path.join(args.dir, "fig_ecdf_by_period.png"), dpi=200)
plt.close(fig)

plc_table = table[table.impl == "plc"]
fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
for ax, current in zip(axes, ("modbus", "opcua")):
    for number, group in plc_table[plc_table.protocol == current].groupby("N"):
        group = group.sort_values("period_ms")
        ax.plot(group.period_ms, group.median_ms, "o-", label=f"N={number}, медіана")
        ax.plot(group.period_ms, group.p95_ms, "s:", color=ax.lines[-1].get_color(), alpha=.7, label=f"N={number}, p95")

    ax.set_xticks([1, 10, 50])
    ax.set_xlabel("Період задачі ПЛК, мс")
    ax.set_title(PROTOCOLS[current])
    ax.grid(alpha=.3)
    ax.set_ylabel("Затримка, мс")
    ax.set_ylim(bottom=0)
    format_axes(ax)
    if ax.lines:
        ax.legend(fontsize=7, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.22))
fig.tight_layout()
fig.savefig(os.path.join(args.dir, "fig_latency_vs_period.png"), dpi=200, bbox_inches="tight")
plt.close(fig)

print("saved: metrics.csv, metrics.md and 3 figures in", args.dir)
