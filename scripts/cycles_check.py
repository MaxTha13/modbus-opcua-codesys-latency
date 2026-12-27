import argparse
import asyncio
import sys
import time
from asyncua import Client

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="opc.tcp://127.0.0.1:4840")
parser.add_argument("--user")
parser.add_argument("--password")
parser.add_argument("--period-ms", type=float, required=True)
parser.add_argument("--seconds", type=float, default=5)
parser.add_argument("--node", default="ns=4;s=|var|CODESYS Control Win V3 x64.Application.GVL.w000")
args = parser.parse_args()


async def main():
    client = Client(args.url, timeout=5)
    if args.user:
        client.set_user(args.user)
        client.set_password(args.password)

    async with client:
        node = client.get_node(args.node)

        value1 = await node.read_value()
        time1 = time.perf_counter()
        await asyncio.sleep(args.seconds)
        value2 = await node.read_value()
        time2 = time.perf_counter()

        measured = ((value2 - value1) % 65536) / (time2 - time1)
        expected = 1000.0 / args.period_ms

        if abs(measured - expected) / expected <= 0.10:
            result = "OK"
            code = 0
        else:
            result = "MISMATCH"
            code = 1

        print(f"cycles/s measured {measured:.1f}, expected {expected:.1f} -> {result}")
        return code


sys.exit(asyncio.run(main()))
