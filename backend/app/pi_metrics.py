"""Sample Raspberry Pi CPU %, memory and SoC temperature over SSH while a model call runs.

Nothing is installed on the Pi: a shell loop reads /proc/stat, /proc/meminfo and the
thermal zone, and stops when the SSH connection closes.
"""
import subprocess
import threading
from dataclasses import dataclass

REMOTE_LOOP = (
    "while true; do head -1 /proc/stat; "
    "grep -E '^(MemTotal|MemAvailable):' /proc/meminfo; "
    "cat /sys/class/thermal/thermal_zone0/temp; echo ---; sleep {interval}; done"
)


@dataclass
class Sample:
    cpu_total: int
    cpu_idle: int
    mem_used_mb: float
    temp_c: float


def parse_block(lines: list[str]) -> Sample:
    cpu = [int(x) for x in lines[0].split()[1:]]
    idle = cpu[3] + (cpu[4] if len(cpu) > 4 else 0)  # idle + iowait
    mem = {line.split(":")[0]: int(line.split()[1]) for line in lines[1:3]}
    used_mb = (mem["MemTotal"] - mem["MemAvailable"]) / 1024
    return Sample(sum(cpu), idle, round(used_mb, 1), round(int(lines[3]) / 1000, 1))


def aggregate(samples: list[Sample]) -> dict:
    """min/avg/peak for memory and temperature; avg/peak CPU % from consecutive samples."""
    if not samples:
        return {}
    cpu = []
    for a, b in zip(samples, samples[1:], strict=False):
        dt = b.cpu_total - a.cpu_total
        if dt > 0:
            cpu.append(100 * (1 - (b.cpu_idle - a.cpu_idle) / dt))
    mem = [s.mem_used_mb for s in samples]
    temp = [s.temp_c for s in samples]
    out = {
        "samples": len(samples),
        "mem_used_mb_min": min(mem), "mem_used_mb_avg": round(sum(mem) / len(mem), 1), "mem_used_mb_peak": max(mem),
        "temp_c_min": min(temp), "temp_c_avg": round(sum(temp) / len(temp), 1), "temp_c_peak": max(temp),
    }
    if cpu:
        out |= {"cpu_pct_avg": round(sum(cpu) / len(cpu), 1), "cpu_pct_peak": round(max(cpu), 1)}
    return out


class PiMonitor:
    """Context manager: `with PiMonitor(host) as m: ...; m.summary()`."""

    def __init__(self, host: str, interval_s: float = 0.5, key_path: str | None = None,
                 known_hosts: str | None = None):
        self.host, self.interval_s = host, interval_s
        self.key_path, self.known_hosts = key_path, known_hosts
        self.samples: list[Sample] = []
        self._proc: subprocess.Popen | None = None
        self._thread: threading.Thread | None = None
        self._ready = threading.Event()

    def _read(self):
        block: list[str] = []
        for line in self._proc.stdout:
            line = line.strip()
            if line == "---":
                try:
                    self.samples.append(parse_block(block))
                except (ValueError, IndexError, KeyError):
                    pass
                self._ready.set()
                block = []
            else:
                block.append(line)
        self._ready.set()

    def ssh_command(self) -> list[str]:
        cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8"]
        if self.key_path:
            cmd += ["-i", self.key_path, "-o", "IdentitiesOnly=yes"]
        if self.known_hosts:
            cmd += ["-o", f"UserKnownHostsFile={self.known_hosts}", "-o", "StrictHostKeyChecking=yes"]
        return cmd + [self.host, REMOTE_LOOP.format(interval=self.interval_s)]

    def __enter__(self):
        self._proc = subprocess.Popen(
            self.ssh_command(),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
        )
        self._thread = threading.Thread(target=self._read, daemon=True)
        self._thread.start()
        self._ready.wait(timeout=10)  # get a baseline sample before the model call starts
        return self

    def __exit__(self, *exc):
        if self._proc:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        if self._thread:
            self._thread.join(timeout=5)
        return False

    def summary(self) -> dict:
        return aggregate(self.samples)
