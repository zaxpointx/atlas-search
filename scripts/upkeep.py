#!/usr/bin/env python3
"""One report on what has gone out of date in the four atlases. It changes nothing.

quiet    GitHub projects that are archived, moved, gone, or have had no commit or release in a year,
         and ORNL catalog rows whose status disagrees
stale    index entries last checked more than --days ago
guides   outside guides that changed since the version pinned in library/guides.lock.json
links    outside links that are dead (slow: a few minutes)

Run with no names to do all four. Needs the network, and `gh` signed in for the quiet check.
"Active" means a commit on the default branch, or a release, in the last 12 months.
"""
import argparse
import concurrent.futures as futures
import csv
import datetime
import hashlib
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECTS = ROOT.parent
ATLASES = ('ornl-public-tech-research', 'national-labs-atlas', 'cyber-learning-atlas', 'software-engineering-atlas')
CATALOGS = ('discovery/catalog.csv', 'atlas/cyber/cyber-catalog.csv')
TODAY = datetime.date.today()
REPO = re.compile(r'https://github\.com/([\w.-]+)/([\w.-]+)')
NOT_REPOS = {'orgs', 'topics', 'features', 'search', 'sponsors', 'marketplace', 'zaxpointx'}
URL = re.compile(r'https://[^\s)\]>"\'`|,;]+')
AGENT = {'User-Agent': 'Mozilla/5.0 (compatible; atlas-upkeep/1)'}


def rows(path):
    with path.open(newline='', encoding='utf-8') as handle:
        return list(csv.DictReader(handle))


def pages():
    for atlas in ATLASES:
        for path in sorted((PROJECTS / atlas).rglob('*')):
            inside = path.relative_to(PROJECTS / atlas)
            if path.suffix in ('.md', '.csv') and not any(p.startswith('.') or p in ('atlas-rebuild', 'raw') for p in inside.parts):
                yield atlas, inside, path.read_text(encoding='utf-8', errors='replace')


def repo_names(text):
    for owner, name in REPO.findall(text):
        name = re.sub(r'\.git$', '', name.rstrip('.'))
        if owner not in NOT_REPOS and name:
            yield f'{owner}/{name}'


def github(names, size=40):
    """Ask GitHub about many repositories at once. Returns name -> facts, or None when it is gone or private."""
    def batch(part):
        fields = 'nameWithOwner isArchived defaultBranchRef{target{... on Commit{committedDate}}} releases(first:1,orderBy:{field:CREATED_AT,direction:DESC}){nodes{publishedAt}}'
        query = '{' + ' '.join(f'r{i}:repository(owner:{json.dumps(n.split("/")[0])},name:{json.dumps(n.split("/")[1])}){{{fields}}}' for i, n in enumerate(part)) + '}'
        done = subprocess.run(['gh', 'api', 'graphql', '-f', 'query=' + query], capture_output=True, text=True, timeout=90)
        try:
            data = json.loads(done.stdout)['data']
        except (ValueError, KeyError, TypeError):
            raise SystemExit(f'GitHub did not answer: {done.stderr.strip()[:200]}')
        return {n: data.get(f'r{i}') for i, n in enumerate(part)}
    found = {}
    with futures.ThreadPoolExecutor(4) as pool:
        for part in pool.map(batch, [names[i:i + size] for i in range(0, len(names), size)]):
            found.update(part)
    return found


def state(facts):
    """(active, quiet, archived or gone) and the last date that supports it."""
    if not facts:
        return 'gone', ''
    commit = ((facts['defaultBranchRef'] or {}).get('target') or {}).get('committedDate') or ''
    release = (facts['releases']['nodes'] or [{}])[0].get('publishedAt') or ''
    last = max(commit, release)[:10]
    if facts['isArchived']:
        return 'archived', last
    return ('active' if last >= (TODAY - datetime.timedelta(days=365)).isoformat() else 'quiet'), last


def quiet(args):
    where = {}
    for atlas, path, text in pages():
        for name in repo_names(text):
            where.setdefault(name.lower(), (name, set()))[1].add(f'{atlas}/{path}')
    facts = github(sorted(n for n, _ in where.values()))
    out = []
    for name, places in sorted(where.values()):
        kind, last = state(facts[name])
        moved = facts[name] and facts[name]['nameWithOwner'].lower() != name.lower()
        if kind != 'active' or moved:
            out.append(f'{kind}{", now " + facts[name]["nameWithOwner"] if moved else ""}  {name}  last {last or "unknown"}  ({sorted(places)[0]}{" +" + str(len(places) - 1) if len(places) > 1 else ""})')
    for catalog in CATALOGS:
        for row in rows(PROJECTS / ATLASES[0] / catalog):
            names = list(dict.fromkeys(repo_names(row['repo_url'])))
            states = [state(facts.get(n) or facts.get(where.get(n.lower(), (n,))[0])) for n in names]
            best = max(states, key=lambda s: (s[0] == 'active', s[1]), default=('unknown', ''))
            if row['status'] in ('active', 'quiet', 'archived', 'unknown') and row['status'] != best[0]:
                out.append(f'STATUS  {catalog} {row["id"]}: says {row["status"]}, evidence says {best[0]} (last {best[1] or "none"})')
    print(f'{len(where)} GitHub projects checked')
    return out


def stale(args):
    limit, out = (TODAY - datetime.timedelta(days=args.days)).isoformat(), []
    for atlas in ATLASES[1:]:
        out += [f'{r["date_checked"]}  {atlas}  {r["id"]}' for r in rows(PROJECTS / atlas / 'index/entries.csv') if r['date_checked'] < limit]
    for path in sorted((PROJECTS / ATLASES[0]).glob('projects/*.md')) + sorted((PROJECTS / ATLASES[0]).glob('atlas/cyber/briefs/*.md')):
        dates = re.findall(r'20\d\d-\d\d-\d\d', path.read_text(encoding='utf-8'))
        last = max((d for d in dates if d <= TODAY.isoformat()), default='')
        if last < limit:
            out.append(f'{last or "no date"}  {ATLASES[0]}  {path.stem}')
    return sorted(out)


def guides(args):
    config = json.loads((ROOT / 'library/guides.json').read_text())['sources']
    lock = json.loads((ROOT / 'library/guides.lock.json').read_text())

    def one(source):
        locked = lock[source['id']]
        try:
            if 'repo' in source:
                done = subprocess.run(['git', 'ls-remote', f'https://github.com/{source["repo"]}.git', source['ref']],
                                      capture_output=True, text=True, timeout=40, check=True)
                same = locked['commit'] in done.stdout
            else:
                same = all(hashlib.sha256(get(p['url'])).hexdigest() == p['sha256'] for p in list(locked['pages'].values())[:5])
        except (OSError, subprocess.SubprocessError) as exc:
            return f'could not check  {source["id"]}  ({type(exc).__name__})'
        return '' if same else f'changed since {locked["fetched"]}  {source["id"]}'
    with futures.ThreadPoolExecutor(8) as pool:
        return [x for x in pool.map(one, config) if x]


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=25) as response:
        return response.read()


def probe(url):
    for method in ('HEAD', 'GET'):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method=method, headers=AGENT), timeout=15) as response:
                return response.status
        except urllib.error.HTTPError as exc:
            code = exc.code
        except (OSError, ValueError) as exc:
            code = 'no such site' if 'nodename' in str(exc) or 'not known' in str(exc) else 'no answer'
    return code


def links(args):
    where = {}
    for atlas, path, text in pages():
        for url in URL.findall(text):
            url = url.rstrip('.,;:*').split('#')[0]
            if 'github.com/zaxpointx' not in url:
                where.setdefault(url, f'{atlas}/{path}')
    urls = sorted(where, key=lambda u: hashlib.sha256(u.encode()).hexdigest())  # mixed order, so no site gets a burst
    if args.sample:
        urls = urls[:args.sample]
    with futures.ThreadPoolExecutor(24) as pool:
        codes = dict(zip(urls, pool.map(probe, urls)))
    unsure = sum(1 for c in codes.values() if c not in (404, 410, 'no such site') and not (isinstance(c, int) and c < 400))
    print(f'{len(urls)} links tried, {unsure} blocked the check or did not answer')
    return [f'{codes[u]}  {u}  ({where[u]})' for u in sorted(urls) if codes[u] in (404, 410, 'no such site')]


CHECKS = {'quiet': quiet, 'stale': stale, 'guides': guides, 'links': links}
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('checks', nargs='*', choices=[*CHECKS, []], help='quiet, stale, guides, links')
    parser.add_argument('--days', type=int, default=180, help='an entry is stale after this many days (default 180)')
    parser.add_argument('--sample', type=int, help='try only this many links')
    arguments = parser.parse_args()
    for name in arguments.checks or CHECKS:
        print(f'\n== {name}')
        found = CHECKS[name](arguments)
        print('\n'.join(found) or 'nothing to report')
    sys.exit(0)
