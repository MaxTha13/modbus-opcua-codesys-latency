import argparse
import asyncio
import struct
import time

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, default=1502)
args = parser.parse_args()

start_time = time.monotonic()


async def handle(reader, writer):
    try:
        while True:
            header = await reader.readexactly(7)
            number, protocol, length, unit = struct.unpack(">HHHB", header)
            request = await reader.readexactly(length - 1)
            function = request[0]

            if function == 4:
                first, quantity = struct.unpack(">HH", request[1:5])
                counter = int((time.monotonic() - start_time) * 100)

                values = []
                for i in range(quantity):
                    values.append((counter + first + i) & 0xFFFF)

                data = struct.pack(f">{quantity}H", *values)
                answer = bytes([4, len(data)]) + data
            else:
                answer = bytes([function | 0x80, 1])

            writer.write(struct.pack(">HHHB", number, 0, len(answer) + 1, unit) + answer)
            await writer.drain()
    except (asyncio.IncompleteReadError, ConnectionError):
        pass
    finally:
        writer.close()


async def main():
    server = await asyncio.start_server(handle, "127.0.0.1", args.port)
    print("listening on", args.port)
    async with server:
        await server.serve_forever()


asyncio.run(main())
