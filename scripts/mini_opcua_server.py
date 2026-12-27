import argparse
import asyncio
import time
from asyncua import Server, ua

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, default=14840)
args = parser.parse_args()


async def main():
    server = Server()
    await server.init()
    server.set_endpoint(f"opc.tcp://127.0.0.1:{args.port}")
    server.set_security_policy([ua.SecurityPolicyType.NoSecurity])

    namespace = await server.register_namespace("urn:thesis:mini")
    print("namespace index:", namespace)
    folder = await server.nodes.objects.add_object(namespace, "Data")

    nodes = []
    for i in range(100):
        name = f"w{i:03d}"
        value = ua.Variant(0, ua.VariantType.UInt16)
        node = await folder.add_variable(ua.NodeId(name, namespace), name, value)
        nodes.append(node)

    start_time = time.monotonic()

    async with server:
        print("listening on", args.port)
        while True:
            counter = int((time.monotonic() - start_time) * 2)
            for i in range(100):
                value = ua.Variant((counter + i) & 0xFFFF, ua.VariantType.UInt16)
                await nodes[i].write_value(ua.DataValue(value))
            await asyncio.sleep(0.5)


asyncio.run(main())
