import os
import subprocess
from collections import Counter

DEFAULT_TSHARK = r"C:\Program Files\Wireshark\tshark.exe"


def extract(pcap, port, tshark=DEFAULT_TSHARK):
    text_file = pcap + ".txt"

    if os.path.exists(text_file) and os.path.getmtime(text_file) >= os.path.getmtime(pcap):
        lines = open(text_file).read().splitlines()
    else:
        command = [tshark, "-r", pcap, "-Y", f"tcp.port=={port}", "-T", "fields",
                   "-e", "frame.time_epoch", "-e", "tcp.srcport", "-e", "tcp.dstport",
                   "-e", "tcp.len", "-e", "frame.len", "-E", "separator=,"]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError("tshark failed: " + result.stderr[:300])
        lines = result.stdout.splitlines()
        open(text_file, "w").write("\n".join(lines))

    frames = []
    for line in lines:
        parts = line.split(",")
        if len(parts) < 5:
            continue
        try:
            frames.append((float(parts[0]), int(parts[1]), int(parts[2]), int(parts[3]), int(parts[4])))
        except ValueError:
            pass
    return frames


def transactions(frames, port):
    request_sizes = Counter()
    answer_sizes = Counter()
    for moment, source, target, size, frame_size in frames:
        if size > 0 and target == port:
            request_sizes[size] += 1
        elif size > 0 and source == port:
            answer_sizes[size] += 1

    if not request_sizes or not answer_sizes:
        return []

    request_size = request_sizes.most_common(1)[0][0]
    answer_size = answer_sizes.most_common(1)[0][0]

    pairs = []
    request_time = None
    for moment, source, target, size, frame_size in frames:
        if target == port and size == request_size:
            request_time = moment
        elif source == port and size > 0 and request_time is not None:
            if abs(size - answer_size) <= 0.10 * answer_size:
                pairs.append((request_time, moment, size))
                request_time = None

    result = []
    for i in range(len(pairs)):
        start, end, size = pairs[i]

        if i + 1 < len(pairs):
            next_start = pairs[i + 1][0]
        else:
            next_start = end + 0.001

        wire_bytes = 0
        payload_bytes = 0
        for frame in frames:
            if start <= frame[0] < next_start:
                payload_bytes += frame[3]
                wire_bytes += frame[4]

        result.append({"latency_ms": (end - start) * 1000.0,
                       "req_len": request_size, "resp_len": size,
                       "wire_bytes": wire_bytes, "payload_bytes": payload_bytes})
    return result
