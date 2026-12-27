import argparse
import asyncio
import csv
import random
import time
from asyncua import Client
from precise_pause import precise_pause

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="opc.tcp://127.0.0.1:4840")
parser.add_argument("--n", type=int, required=True)
parser.add_argument("--count", type=int, default=1100)
parser.add_argument("--user", default=None)
parser.add_argument("--password", default=None)
parser.add_argument("--jitter-ms", type=float, default=0.0)
parser.add_argument("--ns", type=int, default=4)
parser.add_argument("--prefix", default="|var|CODESYS Control Win V3 x64.Application.GVL.w")
parser.add_argument("--out", default=None)
args = parser.parse_args()


async def main():
    client = Client(args.url, timeout=5)
    if args.user:
        client.set_user(args.user)
        client.set_password(args.password)

    async with client:
        nodes = []
        for i in range(args.n):
            nodes.append(client.get_node(f"ns={args.ns};s={args.prefix}{i:03d}"))

        await client.read_values(nodes)

        file_name = args.out or f"opcua_N{args.n}.csv"
        file = open(file_name, "w", newline="")
        writer = csv.writer(file)
        writer.writerow(["i", "client_latency_ms"])

        for i in range(args.count):
            start = time.perf_counter()
            await client.read_values(nodes)
            end = time.perf_counter()

            writer.writerow([i, (end - start) * 1000])

            if args.jitter_ms > 0:
                precise_pause(random.uniform(0, args.jitter_ms) / 1000)

        file.close()
        print("done ->", file_name)


asyncio.run(main())
