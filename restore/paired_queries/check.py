"""Bind the per-query results to the archive and reconstruct the aggregate comparisons."""
from collections import Counter
import argparse
import gzip
import hashlib
import json
from probe import HERE, cases, inventory, require, sha, summary


def counts(rows):
    return dict(submissions=len(rows), questions=len({k for k, run in rows}),
                sessions=len({(k.split('-')[0], run) for k, run in rows}))


def audit(lang):
    raw = gzip.decompress((HERE / (lang + '.jsonl.gz')).read_bytes())
    original = {(j['id'], k): (j['family'], q) for j, queries in inventory(lang)
                for k, q in queries.items()}
    rows = {}
    for row in map(json.loads, raw.splitlines()):
        k = row['question'], row['run']
        family, query = original[k]
        require(k not in rows and row['family'] == family and row['sha256'] == sha(query), k)
        outcomes = row['outcomes']
        require(set(outcomes) == set(cases(family, lang)), k)
        require(all(s in {'exact', 'extra', 'missing', 'different'} for s in outcomes.values()), k)
        rows[k] = row
    require(rows.keys() == original.keys(), 'Question/run inventory')
    passed = {k: r['outcomes'] for k, r in rows.items() if r['outcomes']['base'] == 'exact'}
    lost = rows.keys() - passed.keys()
    for k in lost:
        require(rows[k]['family'] == 'revision_chain' and lang == 'cypher' and
                rows[k]['outcomes']['ascending'] == 'exact' and
                rows[k]['outcomes']['ascending_part'] == 'extra' and
                '.tdocNumber < nodes(rp)' in original[k][1], k)
    # Comparisons require the *same* query on the positive and negative input.
    for k, r in passed.items():
        require(r['whole'] == 'exact' and r['pending'] == 'exact' and
                r['part'] in {'exact', 'extra'}, k)
        if 'other_release' in r:
            require(r['same_release'] == 'exact' and r['other_release'] in {'exact', 'extra'}, k)
        if lang == 'cypher':
            require(r['whole_unmarked'] == 'exact' and r['part_unmarked'] == r['part'], k)
    part = {k for k, r in passed.items() if r['part'] == 'extra'}
    release = {k for k, r in passed.items() if r.get('other_release') == 'extra'}
    fields = ('assessmentMethod', 'resolutionScope', 'whole_target', 'subdocument')
    result = dict(uncompressed_sha256=hashlib.sha256(raw).hexdigest(),
                  executions=sum(len(r['outcomes']) for r in rows.values()),
                  archived_exact=counts(rows), base_exact=counts(passed), excluded_base=counts(lost),
                  unwanted_part=counts(part), unwanted_release=counts(release),
                  either=counts(part | release), both=counts(part & release),
                  cases=summary(rows.values()))
    if lang == 'cypher':
        result['literal_mentions_in_base_matches'] = {
            f: sum(f.lower() in original[k][1].lower() for k in passed) for f in fields}
    else:
        require(all('%doc%' in original[k][1].lower() for k in part), 'Scope substring')
        result['unwanted_part_sessions'] = Counter(k.split('-')[0] + '_' + run for k, run in part)
    return result, passed


def report():
    result, passed = {}, {}
    for lang in ('sql', 'cypher'):
        result[lang], passed[lang] = audit(lang)
    common = passed['sql'].keys() & passed['cypher'].keys()
    matched = {}
    for case in ('part', 'other_release', 'whole', 'pending', 'branch'):
        keys = [k for k in common if case in passed['sql'][k]]
        matched[case] = {lang: Counter(rows[k][case] for k in keys) for lang, rows in passed.items()}
    result['same_question_and_run_label'] = matched
    return json.dumps(result, sort_keys=True, indent=2) + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--print', action='store_true', help='Print regenerated summary')
    args = parser.parse_args()
    actual = report()
    if args.print:
        print(actual, end='')
    else:
        require(actual == (HERE / 'summary.json').read_text(), 'summary.json mismatch')
        print('Verified first submissions, outcomes, paired controls and summary.json.')
