"""Build the interactive explorer (explorer.html) from the coded data. Run from research/: python3 viz/build_explorer.py OUT"""
import csv, datetime as dt, json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H)
load = lambda p: json.load(open(f'{R}/{p}', encoding='utf-8'))
REPORTS = [  # slug, prefix, prefix in the 2022-on coding files, name
    ('ageing', 'AGE', None, 'Ageing'), ('catapults', 'CAT', None, 'Catapults'), ('battery-strategy', 'BAT', None, 'Battery strategy'),
    ('nature-based-solutions', 'NBS', 'NBS', 'Nature-based solutions'), ('science-and-technology-superpower', 'SUP', 'SUP', 'S&T superpower'),
    ('neglected-pollutants', 'POL', 'POL', 'Neglected pollutants'), ('long-duration-energy-storage', 'LDES', 'LDES', 'Long-duration storage'),
    ('engineering-biology', 'EB', 'EB', 'Engineering biology'), ('bleeding-to-death', 'BLD', 'BLD', 'Bleeding to death'),
    ('rebuilding-forensic-science', 'RFS', 'FOR', 'Forensic science')]
IDX = {r[0]: i for i, r in enumerate(REPORTS)}


def data():
    recs = list(csv.DictReader(open(f'{R}/data/recs.csv', encoding='utf-8')))
    gist, size, veh = load('coding/gists.json')['gists'], load('coding/size_2022on.json'), load('coding/vehicle_2022on.json')
    tm = load('coding/timing_2022_2024.json')['codes']
    rows = []
    for x in sorted(recs, key=lambda x: (IDX[x['report']], int(x['n']))):
        i = IDX[x['report']]; _, pre, pre2, _ = REPORTS[i]
        k = f"{pre2}{x['n']}"; z = size.get(k) or {}; t = tm.get(k) or {}
        names = ''.join(c for c, f in (('O', 'who'), ('D', 'due'), ('N', 'num')) if x[f] == '1')
        rows.append([i, int(x['n']), x['ask'], names, x['stance'], int(x['dated_commitment'] == '1'), x['later'], x['outcome'],
                     z.get('size', ''), int(z['money']) if z else '', int(veh[k]) if k in veh else '', t.get('first', ''), t.get('current', ''),
                     gist[pre + x['n']].replace("'", '’')])
    reps = [{'name': n, 'year': next(x['report_date'][:4] for x in recs if x['report'] == s), 'slug': s if p2 else ''} for s, _, p2, n in REPORTS]
    asof = dt.date(2026, 12, 15)
    timed = [{'rep': i, 'obs': round((asof - dt.date.fromisoformat(next(x['gr_date'] for x in recs if x['report'] == REPORTS[i][0]))).days / 30.44, 1)} for i in range(3, 7)]
    return {'reports': reps, 'timed': timed, 'rows': rows}


if __name__ == '__main__':
    d = data()
    assert len(d['rows']) == 260
    out = '{"reports":' + json.dumps(d['reports'], ensure_ascii=False) + ',"timed":' + json.dumps(d['timed']) + ',"rows":[\n' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in d['rows']) + ']}'
    page = open(f'{H}/explorer_template.html', encoding='utf-8').read().replace('__DATA__', out.replace('</', '<\\/'))
    open(sys.argv[1], 'w', encoding='utf-8').write(page)
    print(len(page), 'bytes;', d['timed'])
