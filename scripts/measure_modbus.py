import argparse
import csv
import random
import socket
import time
from pymodbus.client import ModbusTcpClient
from precise_pause import precise_pause

parser = argparse.ArgumentParser()
parser.add_argument("--host", default="127.0.0.1")
parser.add_argument("--port", type=int, default=502)
parser.add_argument("--n", type=int, required=True)
parser.add_argument("--count", type=int, default=1100)
parser.add_argument("--jitter-ms", type=float, default=0.0)
parser.add_argument("--out", default=None)
args = parser.parse_args()

client = ModbusTcpClient(args.host, port=args.port, timeout=2)
assert client.connect(), "no connection"
try:
    client.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
except Exception as error:
    print("TCP_NODELAY not set:", error)

file_name = args.out or f"modbus_N{args.n}.csv"
file = open(file_name, "w", newline="")
writer = csv.writer(file)
writer.writerow(["i", "client_latency_ms"])

for i in range(args.count):
    start = time.perf_counter()
    answer = client.read_input_registers(0, count=args.n)
    end = time.perf_counter()

    if answer.isError():
        print("error at", i, answer)
        break

    writer.writerow([i, (end - start) * 1000])

    if args.jitter_ms > 0:
        precise_pause(random.uniform(0, args.jitter_ms) / 1000)

file.close()
client.close()
print("done ->", file_name)
