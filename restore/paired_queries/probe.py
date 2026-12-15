"""Run matched, synthetic condition checks on archived first submissions."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy
import sqlite3
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CE = ROOT / 'responses/chain_eval'
SCRIPTS = ROOT / 'code/scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark'
REF = runpy.run_path(str(SCRIPTS / 'measure_relational_equivalence.py'))
cell = runpy.run_path(str(SCRIPTS / 'score_chain_eval.py'))['cell_key']
LETTERS = 'ABCDEFGHIJ'
FAMILIES = ['disposition_pack', 'full_chain', 'clause_history', 'revision_chain', 'pack_origin']


def require(test, reason):
    if not test:
        raise ValueError(reason)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def unique(rows, key='id'):
    result = {}
    for row in rows:
        require(row[key] not in result, row[key])
        result[row[key]] = row
    return result


def lines(path):
    return map(json.loads, path.read_bytes().splitlines())


def meetings():
    labels = set()
    for i in range(1, 6):
        path = ROOT / f'sqlite/RAN{i}.sqlite'
        with tempfile.TemporaryDirectory() as tmp:
            if not path.exists():
                target = Path(tmp) / path.name
                with gzip.open(str(path) + '.gz') as stream:
                    target.write_bytes(stream.read())
                path = target
            with closing(sqlite3.connect(f'file:{path}?mode=ro', uri=True)) as db:
                for x, in db.execute('SELECT label FROM meeting UNION SELECT tsg_meeting FROM cr_pack'):
                    if x:
                        labels.add(x.lower().strip())
    return {x + '-e' for x in labels if x + '-e' in labels}


def normalized(rows, fields, kept):
    def key(label, value):
        value = cell(value)
        if label in ('wg_meeting', 'tsg_meeting') and value not in kept:
            return value.removesuffix('-e')
        return value
    return {tuple(key(fields[i] if i < len(fields) else '', v) for i, v in enumerate(row))
            for row in rows}


def inventory(lang):
    items = unique(j for p in ('core', 'ran5') for j in lines(
        ROOT / f'benchmark/items_final/gate/{p}/chain_items_admitted.jsonl'))
    require(len(items) == 667, 'workload')
    kept = meetings()
    task = 'text2' + lang
    counts = Counter()
    eligible = defaultdict(dict)
    for wg in sorted({j['wg'] for j in items.values()}):
        folder = 'subagent_packets_sql' if lang == 'sql' else 'subagent_packets'
        prompts = unique(read(CE / folder / f'{wg}_schema.json')['items'], 'question')
        local = {k for k, j in items.items() if j['wg'] == wg}
        for letter in LETTERS:
            name = f'{wg}_{task}_run{letter}.jsonl'
            data = CE / ('text2sql/' + name if lang == 'sql' else name.replace('_run', '_claude_subagent_run'))
            answers = unique(lines(data))
            queries = unique(lines(CE / 'subagent_queries' / name))
            require(set(answers) == local and len(queries) == len(local), name)
            for uid, a in answers.items():
                j = items[uid]
                prompt = prompts[j['question']]
                text = queries.pop(prompt['id'])[lang]
                attempt, = a['attempts']
                require(a['questionSha256'] == sha(j['question']) and prompt['fields'] == j['fields']
                        and text == attempt[lang] and a['family'] == j['family'], (name, uid))
                require(re.match(r'(?i)^\s*(MATCH|WITH|SELECT)\b', text)
                        and not re.search(r'(?i)\b(CREATE|MERGE|REMOVE|DETACH|DELETE|CALL|SET|LOAD|FOREACH|DROP|ATTACH|PRAGMA)\b', text), uid)
                if a['rows'] is None or normalized(a['rows'], j['fields'], kept) != normalized(j['gold'], j['fields'], kept):
                    continue
                counts['claude_' + task + '_run' + letter] += 1
                if j['family'] in FAMILIES:
                    eligible[uid][letter] = text
    expected = read(ROOT / 'studies/first_response_cost/figure3_identity.json')
    require(counts == expected['methods']['claude_' + task]['exactByRun'], counts)
    require(len(eligible) == 481, len(eligible))
    return [(items[k], eligible[k]) for k in sorted(eligible)]


def cases(family, lang):
    yield from ('base', 'part', 'whole', 'pending')
    if lang == 'cypher':
        yield from ('part_unmarked', 'whole_unmarked')
        if family == 'revision_chain':
            yield from ('ascending', 'ascending_part')
    if family == 'clause_history':
        yield from ('other_release', 'same_release')
    elif family == 'revision_chain':
        yield 'branch'


def fixture(j, case):
    unmarked = case.endswith('_unmarked')
    ascending = case.startswith('ascending')
    case = case.removeprefix('ascending_').removesuffix('_unmarked')
    family, anchor, wg = j['family'], j['anchor'], j['wg']
    cr = '0001'
    spec, release, clause = '38.212', 'Rel-17', '6.2.1'
    if family == 'clause_history':
        spec, suffix = anchor.removeprefix('tdoc:section/').split('-Rel-')
        rel, clause = suffix.split('-', 1)
        release = 'Rel-' + rel
    elif family in ('full_chain', 'disposition_pack'):
        cr, spec = re.search(r'\(CR (\d+) to TS ([\d.-]+)\)', j['question']).groups()
    pack = anchor.split('/')[-1] if family == 'pack_origin' else 'RP-219991'
    meeting = wg + '#105'
    orig = anchor.removeprefix('tdoc:') if family == 'revision_chain' else None
    docs, answer = [], []
    for k in range(1 + int(case in ('other_release', 'same_release', 'branch'))):
        number = (anchor.removeprefix('tdoc:') if family in ('full_chain', 'disposition_pack')
                  else 'R' + wg[-1] + '-219999' + str(k))
        if ascending:
            number = 'R' + wg[-1] + '-269999' + str(k)
            require(number > orig, j['id'])
        require(orig != number, j['id'])
        target = ('Rel-18' if release == 'Rel-17' else 'Rel-17') if k and case == 'other_release' else release
        doc = dict(number=number, doc='tdoc:' + number, target=target, decisions=[])
        for index, code in enumerate(['agreed'] + (['endorsed'] if case in ('part', 'whole', 'pending') else [])):
            scope = 'subdocument' if index and case == 'part' else 'whole_target'
            verified = 'pending' if index and case == 'pending' else 'source_verified'
            code_id = 'DOC-105-' + number + '-' + str(index)
            doc['decisions'].append(dict(id=code_id, code=code, scope=scope, verified=verified,
                                         marker=None if index and unmarked else 'document_disposition',
                                         assessment=json.dumps(dict(scope=scope)), digest=sha(code_id)))
            if verified == 'source_verified' and scope == 'whole_target' and target == release:
                record = dict(document=number, final_document=number, disposition=code,
                              wg_meeting=meeting, cr_pack=pack, tsg_meeting='RAN#91', clause=clause)
                answer.append(tuple(record[x] for x in j['fields']))
        docs.append(doc)
    return dict(wg=wg, meeting=meeting, pack=pack, pack_id='tdoc:crpack/' + pack,
                section_id=f'tdoc:section/{spec}-{release}-{clause}', clause=clause,
                spec=spec, cr=cr, release=release, orig=orig, docs=docs,
                origin_hash=sha('origin-' + str(orig)), whole=json.dumps(dict(scope='whole_target'))), set(answer)


def tables():
    with closing(sqlite3.connect(f"file:{ROOT / 'sqlite/RAN1.sqlite'}?mode=ro", uri=True)) as db:
        return [sql for sql, in db.execute("SELECT sql FROM sqlite_master WHERE type='table'")]


def fill_sql(db, t):
    def put(table, *row):
        marks = ','.join('?' for v in row)
        db.execute(f'INSERT INTO {table} VALUES({marks})', row)
    put('meeting', 'm', t['meeting'], 105, t['wg'])
    put('cr_pack', t['pack_id'], t['pack'], 'RAN#91', 91)
    put('section', t['section_id'], t['spec'], t['release'], t['clause'])
    if t['orig']:
        put('document', 'tdoc:' + t['orig'], t['orig'], 'tdoc:CR', t['cr'], t['spec'], t['release'], 'revised', 'm', None)
        put('resolution', 'origin', 'm')
        put('disposition', 'origin-d', 'origin', 'tdoc:' + t['orig'], 'revised', 'source_verified',
            'whole_target', 'synthetic', t['origin_hash'])
    for c in t['docs']:
        doc = c['doc']
        put('document', doc, c['number'], 'tdoc:CR', t['cr'], t['spec'], c['target'], 'agreed', 'm', t['pack'])
        if t['orig']:
            put('revision', 'tdoc:' + t['orig'], doc)
        for table in ('pack_member', 'cr_in_pack'):
            put(table, doc, t['pack_id'])
        for table in ('cr_modifies_section', 'section_modified_by'):
            put(table, doc, t['section_id'])
        for d in c['decisions']:
            put('resolution', d['id'], 'm')
            put('disposition', 'disp-' + d['id'], d['id'], doc, d['code'], d['verified'],
                d['scope'], 'synthetic', d['digest'])


@contextmanager
def sql_session(ddl, t, j, expected):
    with closing(sqlite3.connect(':memory:')) as db:
        for stmt in ddl:
            db.execute(stmt)
        fill_sql(db, t)
        db.execute('PRAGMA query_only=ON')
        for links in REF['VARIANTS'].values():
            q = REF['SQL'][j['family']].format(**links)
            require(set(db.execute(q, j)) == expected, ('SQL reference', j['id']))
        yield lambda q: db.execute(q).fetchall()


CREATE_GRAPH = """
CREATE (m:Meeting {id:'m',meetingNumber:$meeting, canonicalMeetingNumber:$meeting,
                   workingGroup:$wg,meetingNumberInt:105}),
       (p:CRPack {crPackId:$pack,tsgMeeting:'RAN#91'}),
       (s:Section {sectionNumber:$clause,specNumber:$spec,sectionId:substring($section_id,13)}),
       (sp:Spec {specNumber:$spec,specRelease:$release}),
       (s)-[:BELONGS_TO_SPEC]->(sp), (sp)-[:HAS_SECTION]->(s)
WITH m,p,s
UNWIND $docs AS c
CREATE (t:Tdoc:CR {tdocNumber:c.number,id:c.doc,crNumber:$cr,tsgCRPack:$pack,
                  _targetRelease:'tdoc:release/'+replace(c.target,'-','_'),status:'agreed'})
MERGE (r:Release {releaseName:c.target,id:'tdoc:release/'+replace(c.target,'-','_')})
CREATE (t)-[:TARGET_RELEASE]->(r), (t)-[:PRESENTED_AT]->(m),
       (p)-[:HAS_CR]->(t), (t)-[:BELONGS_TO_CR_PACK]->(p),
       (t)-[:MODIFIES_SECTION]->(s), (s)-[:MODIFIED_BY_CR]->(t)
FOREACH (d IN c.decisions |
 CREATE (x:DecisionDisposition {assessmentMethod:d.assessment,dispositionCode:d.code,
         dispositionId:d.id, targetTdocNumber:c.number, evidenceStatus:d.verified,
         evidencePath:'synthetic', evidenceSha256:d.digest}),
        (v:Resolution {resolutionId:d.id, resolutionScope:d.marker}),
        (x)-[:DISPOSITION_TARGET]->(t), (x)-[:DISPOSITION_OF]->(v),
        (v)-[:HAS_DISPOSITION]->(x), (v)-[:MADE_AT]->(m))
"""
REVISION = """
MATCH (m:Meeting)
CREATE (a:Tdoc:CR {tdocNumber:$orig,id:'tdoc:' + $orig,status:'revised',crNumber:$cr}),
       (a)-[:PRESENTED_AT]->(m),
       (x:DecisionDisposition {assessmentMethod:$whole,dispositionCode:'revised',
         dispositionId:'origin-d',targetTdocNumber:$orig,evidenceStatus:'source_verified',
         evidencePath:'synthetic',evidenceSha256:$origin_hash}),
       (v:Resolution {resolutionId:'origin',resolutionScope:'document_disposition'}),
       (x)-[:DISPOSITION_TARGET]->(a), (x)-[:DISPOSITION_OF]->(v),
       (v)-[:HAS_DISPOSITION]->(x), (v)-[:MADE_AT]->(m)
WITH a MATCH (t:Tdoc) WHERE t <> a
CREATE (a)-[:REVISED_TO]->(t), (t)-[:IS_REVISION_OF]->(a)
"""
ANCHOR = {
    'revision_chain': 'MATCH (:Tdoc {tdocNumber:$orig})-[:REVISED_TO*1..]->(t:Tdoc)',
    'full_chain': 'MATCH (t:Tdoc {id:$anchor})-[:MODIFIES_SECTION]->(s:Section)',
    'disposition_pack': 'MATCH (t:Tdoc {id:$anchor})',
    'pack_origin': 'MATCH (t:Tdoc)-[:BELONGS_TO_CR_PACK]->(:CRPack {crPackId:$pack})',
    'clause_history': '''MATCH (t:Tdoc)-[:MODIFIES_SECTION]->(s:Section {sectionId:substring($anchor,13)})
        MATCH (t)-[:TARGET_RELEASE]->(rel:Release), (s)-[:BELONGS_TO_SPEC]->(sp:Spec)
        WHERE rel.releaseName = sp.specRelease''',
}
VALUES = dict(final_document='t.tdocNumber', document='t.tdocNumber', disposition='d.dispositionCode',
              cr_pack='p.crPackId', tsg_meeting='p.tsgMeeting', wg_meeting='m.meetingNumber',
              clause='s.sectionNumber')


@contextmanager
def graph_session(session, t, j, expected):
    tx = session.begin_transaction(timeout=90)
    try:
        tx.run(CREATE_GRAPH, t).consume()
        if t['orig']:
            tx.run(REVISION, t).consume()
        ref = ANCHOR[j['family']] + """
        MATCH (t)<-[:DISPOSITION_TARGET]-(d:DecisionDisposition)-[:DISPOSITION_OF]->(:Resolution)-[:MADE_AT]->(m:Meeting)
        MATCH (t)-[:BELONGS_TO_CR_PACK]->(p:CRPack)
        WHERE d.evidenceStatus='source_verified' AND d.assessmentMethod=$method
        RETURN DISTINCT """ + ','.join(VALUES[k] for k in j['fields'])
        rows = tx.run(ref, t, anchor=j['anchor'], method=json.dumps(dict(scope='whole_target'))).values()
        require({tuple(row) for row in rows} == expected, ('Cypher reference', j['id']))
        yield lambda q: tx.run(q).values()
    finally:
        tx.rollback()


def measure(lang, handle, items):
    for j, qs in items:
        results = {k: {} for k in qs}
        for case in cases(j['family'], lang):
            t, gold = fixture(j, case)
            context = sql_session if lang == 'sql' else graph_session
            with context(handle, t, j, gold) as fetch:
                for run, q in qs.items():
                    rows = fetch(q)
                    # Synthetic meetings have neither electronic nor bis suffixes.
                    actual = normalized(rows, j['fields'], set())
                    target = normalized(gold, j['fields'], set())
                    status = ('exact' if actual == target else 'extra' if target < actual
                              else 'missing' if actual < target else 'different')
                    if status == 'extra':
                        positive = {'part': 'whole', 'part_unmarked': 'whole_unmarked',
                                    'ascending_part': 'ascending_whole', 'other_release': 'same_release',
                                    'pending': 'whole'}[case]
                        _, included = fixture(j, positive)
                        require(actual == normalized(included, j['fields'], set())
                                and len(actual) == len(target) + 1, (j['id'], run, case))
                    results[run][case] = status
        for run, statuses in results.items():
            yield dict(question=j['id'], family=j['family'], run=run, sha256=sha(qs[run]), outcomes=statuses)


def summary(data):
    totals = defaultdict(Counter)
    for r in data:
        for name, status in r['outcomes'].items():
            for group in ('all', r['family']):
                baseline = 'ascending' if name.startswith('ascending') else 'base'
                if name == baseline or r['outcomes'][baseline] == 'exact':
                    totals[group + '/' + name][status] += 1
    return dict(totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('language', choices=['sql', 'cypher'])
    parser.add_argument('--port', type=int, help='Empty disposable local Neo4j test container')
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    lang = args.language
    items = inventory(lang)
    with args.out.open('x', encoding='utf-8') as out:
        def collect(handle):
            for row in measure(lang, handle, items):
                out.write(json.dumps(row, sort_keys=True) + '\n')
        if lang == 'sql':
            require(sqlite3.sqlite_version == '3.37.2', sqlite3.sqlite_version)
            collect(tables())
        else:
            import neo4j
            require(args.port is not None and args.port > 1024, 'Use an empty local test instance.')
            with neo4j.GraphDatabase.driver('bolt://127.0.0.1:' + str(args.port),
                                            notifications_min_severity='OFF') as driver:
                with driver.session(database='neo4j') as session:
                    require(session.run('CALL dbms.components() YIELD versions RETURN versions[0]').single()[0]
                            == '5.26.0', 'Neo4j version')
                    empty = 'MATCH (n) RETURN count(n)'
                    require(session.run(empty).single()[0] == 0, 'Test graph must be empty')
                    collect(session)
                    require(session.run(empty).single()[0] == 0, 'Rollback')
    print(json.dumps(summary(lines(args.out)), sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
