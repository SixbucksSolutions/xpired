"""Put the results of both hosts next to each other: the average of three runs, and their spread.

    python3 compare.py ~/pepsi-results

The spread is the difference between the highest and the lowest of three runs, in percent of their
average. A lead that is not larger than both spreads counts as none.
"""

import json
import re
import sys
from pathlib import Path
from statistics import mean

HOSTS = {"Graviton5": "aarch64", "AMD": "x86_64"}
PRICE = {"Graviton5": 0.19568, "AMD": 0.24344}
root = Path(sys.argv[1]).expanduser()
folders = {host: root / name for host, name in HOSTS.items()}


def spread(runs):
    return (max(runs) - min(runs)) / mean(runs) * 100


def show(name, runs, more_is_better=False):
    a, b = runs.values()
    lead = mean(b) / mean(a) if more_is_better else mean(a) / mean(b)
    noise = max(spread(a), spread(b))
    verdict = f"AMD {(lead - 1) * 100:+6.1f}%" if abs(lead - 1) * 100 > noise else f"None ({(lead - 1) * 100:+.1f}%)"
    print(f"{name:<52}" + "".join(f"{mean(x):>11.4g} ±{spread(x):4.1f}%" for x in (a, b)) + f"   {verdict}")
    return lead


def texts(host, name):
    return [(folders[host] / f"{name}-{n}.txt").read_text() for n in (1, 2, 3)]


print(f"{'':<52}" + "".join(f"{host:>18}" for host in HOSTS) + "   Lead in speed")
print("\nRust alone, battles a second")
prints = set()
for build in ("target", "target-native"):
    for threads in (1, 4):
        runs = {}
        for host in HOSTS:
            found = [re.search(r"([\d.]+) a second.*print (\w+)", t) for t in texts(host, f"battles-{threads}-{build}")]
            runs[host] = [float(m[1]) for m in found]
            prints |= {m[2] for m in found}
        show(f"  {threads} at a time, {build}", runs, more_is_better=True)
        if threads == 4:
            dollar = {host: [x * 3600 / PRICE[host] / 1e6 for x in each] for host, each in runs.items()}
            show(f"  Million battles for a dollar, {build}", dollar, more_is_better=True)
print("Prints:", prints)

print("\nOne roll of the dice, ns")
for build in ("target", "target-native"):
    show(f"  {build}", {h: [mean(map(float, re.findall(r"([\d.]+) ns", t)[1:])) for t in texts(h, f"rolls-{build}")] for h in HOSTS})

print("\ncheck.py, seconds")
for kind in ("check", "check-changed"):
    runs = {}
    for host in HOSTS:
        progress = (folders[host] / "progress.txt").read_text()
        runs[host] = [int(re.search(rf" {kind}-{n}: (\d+) ms, exit 0", progress)[1]) / 1000 for n in (1, 2, 3)]
        assert all("Every check passed" in t for t in texts(host, kind))
    show(f"  {kind}", runs)

for kind in ("speed-1", "speed-4", "speed-native"):
    data = {h: [json.loads((folders[h] / f"{kind}-{n}.json").read_text()) for n in (1, 2, 3)] for h in HOSTS}
    print(f"\n{kind}, ms")
    for h in HOSTS:
        print(" ", data[h][0]["about"])
    first = data["Graviton5"][0]["results"]
    for title, cases in first.items():
        for case, works in cases.items():
            for work, engines in works.items():
                for engine in engines:
                    if engine == "Python" and title not in ("Battles from seeds",):
                        continue
                    runs = {h: [mean(d["results"][title][case][work][engine]) for d in data[h]] for h in HOSTS}
                    show(f"  {engine} {title[:12]}: {case[:16]}: {work}", runs)
