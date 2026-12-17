"""Issue 18. Local fixtures only. Every edit stays in memory."""
from pathlib import Path
import money
from sgx import savedit

def snapshot(b):
    groups, tables = savedit.stat_rows(savedit.section(b, money.SEC_STAT))
    return {(g, i): value for g, cols in groups.items() for i, value in enumerate(cols['value'])}

def run():
    count = 0
    for path in sorted(Path(money.__file__).parent.joinpath('testdata').rglob('*.dat')):
        data = path.read_bytes()
        if not data.startswith(b'JSAV'):
            continue
        rows = money._play_rows(savedit.section(data, money.SEC_STAT))
        if not rows:
            continue
        count += 1
        items = [x for x in money.scan(data)['items'] if x['kind']=='playtime']
        assert len(items)==2
        targets = [18*60+35, 5*60+17] if count%2 else [0, 850*60+1]
        edits = [dict(item, newValue=target) for item,target in zip(items, targets)]
        if count%3==0:
            edits = edits[:1]
        if all(e['value']==e['newValue'] for e in edits):
            unchanged, empty = money.patch(data, edits)
            assert unchanged == data and not empty
            edits[0]['newValue'] = 1 if edits[0]['value'] == 0 else 0
        out, log = money.patch(data, edits)
        assert log
        expected = snapshot(data)
        after = money._play_rows(savedit.section(out, money.SEC_STAT))
        values = [rows[o]['value'] for o in range(3)]
        for e in edits:
            if e['newValue'] != e['value']:
                values[e['inv']+1] = e['newValue']*60000
        values[0] = values[1]+values[2]
        for o,r in rows.items():
            expected[r['group'],r['row']] = values[o]
            assert after[o]['value']==values[o]
        assert snapshot(out)==expected
        if count==1:
            for bad in [-1,60*100000,True,0.5,'10']:
                try:
                    money.patch(data,[dict(items[0], newValue=bad)])
                except money.SaveError:
                    continue
                raise AssertionError(bad)
    assert count
    print('Playtime round trips:',count,'all stats checked')

if __name__=='__main__':
    run()
