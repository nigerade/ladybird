import json
import collections
import os

log_file = os.path.expanduser('~/.ladybird/continuous_test_results.jsonl')
status_counts = collections.Counter()
site_stats = collections.defaultdict(lambda: collections.Counter())
total = 0

if os.path.exists(log_file):
    with open(log_file, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                data = json.loads(line.strip())
                st = data.get('status', 'UNKNOWN')
                url = data.get('url', 'UNKNOWN')
                status_counts[st] += 1
                site_stats[url][st] += 1
                total += 1
            except Exception:
                pass

print(f"=== TOTAL DE TESTES EXECUTADOS: {total} ===")
print("\n=== CONSOLIDAÇÃO GERAL POR STATUS ===")
for st, cnt in status_counts.items():
    pct = (cnt / total) * 100 if total > 0 else 0
    print(f"  {st}: {cnt} ({pct:.1f}%)")

print("\n=== DETALHAMENTO POR SITE ===")
for site, counts in site_stats.items():
    s_cnt = counts.get('SUCCESS', 0)
    t_cnt = sum(counts.values())
    s_pct = (s_cnt / t_cnt) * 100 if t_cnt > 0 else 0
    print(f"  {site}:")
    print(f"    Taxa de Sucesso: {s_pct:.1f}% ({s_cnt}/{t_cnt})")
    for st, c in counts.items():
        print(f"      - {st}: {c}")
