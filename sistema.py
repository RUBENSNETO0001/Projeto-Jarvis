"""Dados do computador para o painel, lidos direto do Linux."""
import glob
import shutil
import time
from pathlib import Path

inicio = time.time()
anterior, cache = [0, 0], [0.0, None]


def ler():
    if time.time() - cache[0] < 1:  # atualiza no máximo uma vez por segundo
        return cache[1]
    cpu = [int(v) for v in Path("/proc/stat").read_text().split("\n")[0].split()[1:9]]
    total, parado = sum(cpu), cpu[3] + cpu[4]
    dt, dp = total - anterior[0], parado - anterior[1]
    anterior[:] = total, parado
    mem = {l.split(":")[0]: int(l.split()[1]) / 1048576 for l in Path("/proc/meminfo").read_text().splitlines()}
    usada = mem["MemTotal"] - mem["MemAvailable"]
    disco = shutil.disk_usage(Path.home())
    baterias = glob.glob("/sys/class/power_supply/BAT*/capacity")
    s = int(time.time() - inicio)
    cache[:] = time.time(), {
        "cpu": round(100 * (dt - dp) / dt) if dt else 0,
        "ram": round(100 * usada / mem["MemTotal"]),
        "ramTexto": f"{usada:.1f} / {mem['MemTotal']:.1f} GB",
        "disco": round(100 * disco.used / disco.total),
        "discoTexto": f"{disco.free / 1e9:.0f} GB livres",
        "bateria": int(Path(baterias[0]).read_text()) if baterias else None,
        "ligado": f"{s // 3600}h {s // 60 % 60}min",
    }
    return cache[1]
