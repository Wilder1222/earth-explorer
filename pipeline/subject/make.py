from features import *
from special import custom
import traceback

if __name__ == "__main__":
    signals = load(root / "analysis.json")
    save(root / "palette.json", palette)
    failed = []
    counts = collections.Counter()
    for i, uid in enumerate(list(map(int, sys.argv[1:])) or records):
        try:
            m = Work(uid, signals)
            scanned = surface(m)
            if uid in custom:
                custom[uid](m)
            elif not scanned and not architecture(m):
                landscape(m)
            m.export()
            counts[m.meta["type"]] += 1
            if i % 80 == 0:
                print(i, uid, counts, flush=True)
        except Exception:
            failed.append(uid)
            if len(failed) < 8:
                traceback.print_exc()
    print(counts, "failed", len(failed), failed[:12])
    if failed:
        save(root / "failed.json", failed)
        sys.exit(1)
