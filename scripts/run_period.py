import argparse
import os
import signal
import subprocess
import sys
import time

parser = argparse.ArgumentParser()
parser.add_argument("mode", choices=["plc", "standalone"])
parser.add_argument("--period-ms", type=float)
parser.add_argument("--user")
parser.add_argument("--password")
parser.add_argument("--outdir", default="results")
parser.add_argument("--count", type=int, default=1100)
parser.add_argument("--jitter-ms", type=float, default=100)
parser.add_argument("--sizes", default="1,10,50,100")
parser.add_argument("--tshark", default=r"C:\Program Files\Wireshark\tshark.exe")
parser.add_argument("--iface", default="Adapter for loopback traffic capture")
args = parser.parse_args()

os.makedirs(f"{args.outdir}/pcap", exist_ok=True)

if args.mode == "plc":
    if args.period_ms is None:
        sys.exit("--period-ms required in plc mode")

    check = subprocess.run([sys.executable, "cycles_check.py", "--user", args.user,
                            "--password", args.password, "--period-ms", str(args.period_ms)])
    if check.returncode == 1:
        sys.exit("Task period does not match -> fix Download/period first. Aborting.")
    if check.returncode != 0:
        sys.exit("cycles_check failed with an error (see message above). Aborting.")

    tag = f"plc_T{args.period_ms:g}"
    modbus_port = 502
    opcua_port = 4840
    modbus_options = ["--port", "502"]
    opcua_options = ["--user", args.user, "--password", args.password]
else:
    tag = "standalone"
    modbus_port = 1502
    opcua_port = 14840
    modbus_options = ["--port", "1502"]
    opcua_options = ["--url", "opc.tcp://127.0.0.1:14840", "--ns", "2", "--prefix", "w"]


def run_test(name, script, port, options):
    csv_file = f"{args.outdir}/{name}.csv"
    pcap_file = f"{args.outdir}/pcap/{name}.pcapng"
    print(">>", name, flush=True)

    flags = 0
    stop_signal = signal.SIGINT
    if os.name == "nt":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP
        stop_signal = signal.CTRL_BREAK_EVENT

    capture = subprocess.Popen([args.tshark, "-i", args.iface, "-f", f"tcp port {port}",
                                "-F", "pcapng", "-w", pcap_file],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               creationflags=flags)
    time.sleep(2.0)

    test = subprocess.run([sys.executable, script, "--n", str(size), "--count", str(args.count),
                           "--jitter-ms", str(args.jitter_ms), "--out", csv_file] + options)
    time.sleep(1.0)

    try:
        capture.send_signal(stop_signal)
        capture.wait(timeout=10)
    except Exception:
        capture.terminate()
        capture.wait()

    if test.returncode != 0:
        sys.exit(f"series failed: {name}")

    pcap_size = 0
    if os.path.exists(pcap_file):
        pcap_size = os.path.getsize(pcap_file)

    print(f"   pcap size: {pcap_size/1024:.0f} KB", flush=True)
    if pcap_size < 10000:
        sys.exit("pcap is empty/too small -> capture is not working (admin rights? interface name?)")


for text in args.sizes.split(","):
    size = int(text)
    run_test(f"{tag}_modbus_N{size}", "measure_modbus.py", modbus_port, modbus_options)
    run_test(f"{tag}_opcua_N{size}", "measure_opcua.py", opcua_port, opcua_options)

print("ALL DONE:", tag)
