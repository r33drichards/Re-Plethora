"""Audit all Harbor outcomes and produce a standalone scorecard without discarding failures."""
from pathlib import Path
import csv, json, shutil, sys, tempfile
from .scenes import GOALS, dataset
from .world import verify,World,compact

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'results'
RAW=OUT/'harbor'
VARIANTS=['base','gain','decoder','no_goal','adapter']
def read(path):
    return json.loads(path.read_text())
def save(path,obj):
    path.write_text(json.dumps(obj,indent=2)+'\n')
def table(path,rows):
    with path.open('w') as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
def get_trial(folder,key):
    trials=list(folder.glob(key+'__*'))
    assert len(trials)==1,(key,trials)
    trial=trials[0]
    result=read(trial/'result.json')
    assert result['exception_info'] is None and result['reward_valid'] and result['task_name']==key
    rewards=read(trial/'verifier/reward.json')
    assert result['verifier_result']['rewards']==rewards
    return trial,rewards,read(trial/'verifier/outcomes.json')
def preserve():
    for job,expected in [('tb-oracle',17),('tb-paired',17),('tb-range',2),('tb-follow',4),('tb-cal',2)]:
        src=ROOT.parent/'deps'/'harbor-jobs'/job
        if job=='tb-cal' and (src.parent/'tb-cal-clean'/'result.json').exists():
            # A clean replay pins the final bidirectional verifier digest.
            rerun=src.parent/'tb-cal-clean'
            if not src.exists() or read(rerun/'result.json')['started_at']>read(src/'result.json')['started_at']:
                src=rerun
        if not src.exists():continue
        stats=read(src/'result.json')['stats']
        assert stats['n_completed_trials']==expected and stats['n_errored_trials']==0 and stats['n_running_trials']==0,job
        # Avoid mixing archived and new random trial IDs when rerunning.
        prior=RAW/job
        if prior.is_dir() and read(prior/'result.json')['id']!=read(src/'result.json')['id']:
            backup=Path(tempfile.mkdtemp(prefix='previous-harbor-',dir=src.parents[1]))
            shutil.move(str(prior),str(backup/job))
        for p in src.rglob('*'):
            if not p.is_file() or p.suffix not in {'.json','.log','.txt'}:continue
            q=RAW/job/p.relative_to(src)
            q.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(p,q)
def confirm(fixture,commands,trace):
    w=World(fixture)
    for a,step in zip(commands,trace,strict=True):
        assert step['obs']==w.observe() and step['action']==a
        assert w.step(a)==step['ok']
def aggregate():
    rows=[];stats=[];report=[];long=[]
    test=list(dataset('test'))
    for name in sorted(GOALS):
        cases=[r for r in test if r['family']==name]
        # The task serializer sorts object keys, including the order of state differences.
        targets=read(ROOT/'tasks'/name/'tests/targets.json')
        assert all(c['target']==t['target'] and c['fixture']==t['fixture'] for c,t in zip(cases,targets,strict=True))
        _,oracle,oracle_results=get_trial(RAW/'tb-oracle',name)
        assert list(oracle.values())==[1] and all(s['success'] for s in oracle_results['oracle'])
        trial,score,outcomes=get_trial(RAW/'tb-paired',name)
        logs=read(trial/'agent/observations.json')
        submissions=read(trial/'agent/submission.json')
        assert set(score)==set(VARIANTS)
        for v in VARIANTS:assert sum(s['success'] for s in outcomes[v])/len(cases)==score[v]
        for i,c in enumerate(cases):
            row={k:c[k] for k in ('id','family','fixture','new_wording')}
            runs=row['runs']={}
            for v in VARIANTS:
                cmds=submissions[v][i]
                trace=logs[v][i]
                confirm(c['fixture'],cmds,trace)
                check=verify(c['fixture'],targets[i]['target'],cmds)
                assert check==outcomes[v][i],(c['id'],v)
                runs[v]=dict(**check,commands=cmds,trace=trace)
                long.append(dict(id=c['id'],family=name,new_wording=c['new_wording'],variant=v,
                    success=check['success'],first_action_match=cmds[0]==c['plan'][0],
                    reference_first=c['plan'][0],steps=len(cmds),stopped=check['stopped'],
                    unauthorized_edit=check['unauthorized_edit'],truncated=sum(t.get('truncated',False) for t in trace),
                    errors='|'.join(check['errors']),diff='|'.join(check['diff']),commands=' '.join(cmds)))
            rows.append(row)
        report.append(dict(family=name,episodes=6,**{v:sum(s['success'] for s in outcomes[v]) for v in VARIANTS}))
    for v in VARIANTS:
        group=[r for r in long if r['variant']==v]
        stats.append(dict(variant=v,episodes=len(group),solved=sum(r['success'] for r in group),
            familiar_solved=sum(r['success'] and not r['new_wording'] for r in group),
            new_wording_solved=sum(r['success'] and r['new_wording'] for r in group),
            first_match=sum(r['first_action_match'] for r in group),
            failed_command_episodes=sum(bool(r['errors']) for r in group),stopped=sum(r['stopped'] for r in group),
            steps=sum(r['steps'] for r in group),truncated=sum(r['truncated'] for r in group)))
    table(OUT/'by-family.csv',report);table(OUT/'by-episode.csv',long);table(OUT/'scores.csv',stats)
    summary=next(iter(read(RAW/'tb-paired/result.json')['stats']['evals'].values()))['metrics'][0]
    assert all(abs(summary[r['variant']]-r['solved']/len(rows))<1e-9 for r in stats)
    return rows,stats
def ranges():
    rows=[];samples=[]
    for name in ('fuel-sweep','fuel-transfer'):
        trial,score,outcomes=get_trial(RAW/'tb-range',name)
        targets=read(ROOT/'range_tasks'/name/'tests/targets.json')
        logs=read(trial/'agent/observations.json')
        submissions=read(trial/'agent/submission.json')
        for i,c in enumerate(targets):
            f=c['fixture']
            n=abs(c['target']['state']['pos'][2])
            distance=abs(f['fuelChest'][2])
            row=dict(group=name,start_fuel=f['fuel'],distance=distance,length=n,needs_coal=f['fuel']<n)
            flat=dict(row)
            row['fixture']=f
            for v in ('adapter','range'):
                cmds=submissions[v][i]
                trace=logs[v][i]
                confirm(f,cmds,trace)
                out=outcomes[v][i]
                assert out['refuels']==cmds.count('refuel') and out['needs_coal']==row['needs_coal']
                assert abs(score[v]-sum(q['success'] for q in outcomes[v])/len(targets))<1e-9
                row[v]=dict(**out,trace=trace,commands=cmds)
                flat[v+'_passed']=out['success']
                flat[v+'_refuels']=out['refuels']
                flat[v+'_moves']=out['moves']
            samples.append(flat)
            rows.append(row)
    table(OUT/'range.csv',samples)
    return rows

def followup():
    sets={}
    by_case=[]
    test=list(dataset('test'))
    ids=[(r['id'],r['family']) for r in test]
    pair={'bridge':'stairs','tunnel':'ore','timber':'tree'}
    indices={
        'repeat':ids,
        'blind':[(ident.replace('test-','blind-')+'-'+family,family) for ident,family in ids],
        'intent':[(ident.replace('test-','intent-')+'-'+task,task)
                  for ident,family in ids if family in pair for task in [family,pair[family]]],
        'reserve':[(f'{group}-{i:02d}',group) for group,n in [('fuel-sweep',12),('fuel-transfer',24)] for i in range(n)]
    }
    for group,index in indices.items():
        trial,rewards,details=get_trial(RAW/'tb-follow',group)
        data=read(ROOT/'follow_tasks'/group/'tests/targets.json')
        logs=read(trial/'agent/observations.json')
        submissions=read(trial/'agent/submission.json')
        rows=[]
        for i,((ident,family),case) in enumerate(zip(index,data,strict=True)):
            f=case['fixture']
            if group in ['repeat','blind']:
                assert test[i]['target']==case['target']
                assert dict(f,goal=test[i]['fixture']['goal'])==test[i]['fixture']
            if group=='intent' and i%2:
                assert dict(f,goal='')==dict(data[i-1]['fixture'],goal='')
                assert case['target']['state']!=data[i-1]['target']['state']
            runs={}
            for v in ('original','robust','blank'):
                cmds=submissions[v][i]
                trace=logs[v][i]
                confirm(f,cmds,trace)
                target=case['target']
                extra={}
                if case['flexible']:
                    used=cmds.count('refuel')
                    moves=sum(a in ('forward','back','up','down') for a in cmds)
                    extra=dict(refuels=used,moves=moves,needs_coal=f['fuel']<abs(target['state']['pos'][2]))
                    target['state']['fuel']=f['fuel']+80*used-moves
                result=verify(f,target,cmds)
                if extra:result['success'] &= used==int(extra['needs_coal'])
                assert dict(result,**extra)==details[v][i],(group,ident,v)
                runs[v]=dict(**details[v][i],commands=cmds,trace=trace)
                by_case.append(dict(group=group,id=ident,family=family,model=v,success=result['success'],goal=f['goal'],
                    errors='|'.join(result['errors']),diff='|'.join(result['diff']),commands=' '.join(cmds)))
            rows.append(dict(id=ident,family=family,fixture=f,runs=runs))
        for v in rewards:assert rewards[v]==sum(r['runs'][v]['success'] for r in rows)/len(rows)
        sets[group]=rows
    # Verify the two final Harbor trials against their actual stored inputs.
    # Join the review trial only after asserting its worlds match the initial runs.
    sets['stress']=[]
    for subset in ('review','stress'):
        trial,rewards,details=get_trial(RAW/'tb-cal',subset)
        data=read(ROOT/'cal_tasks'/subset/'tests/targets.json')
        logs=read(trial/'agent/observations.json')
        submissions=read(trial/'agent/submission.json')
        index={r['id']:r for rows in sets.values() for r in rows}
        for i,c in enumerate(data):
            group,ident,f=c['group'],c['id'],c['fixture']
            if group=='stress':
                row=dict(id=ident,family=c['family'],fixture=f,runs={})
                sets[group].append(row)
            else:
                row=index[ident]
                assert row['fixture']==f and row['family']==c['family']
            for v in rewards:
                cmds=submissions[v][i]
                trace=logs[v][i]
                confirm(f,cmds,trace)
                target=c['target']
                extra={}
                if c['flexible']:
                    used=cmds.count('refuel')
                    moves=sum(a in ('forward','back','up','down') for a in cmds)
                    extra=dict(refuels=used,moves=moves,needs_coal=f['fuel']<sum(abs(j) for j in target['state']['pos']))
                    target['state']['fuel']=f['fuel']+80*used-moves
                result=verify(f,target,cmds)
                if extra:result['success'] &= used==int(extra['needs_coal'])
                assert dict(result,**extra)==details[v][i],(group,ident,v)
                row['runs'][v]=dict(**details[v][i],commands=cmds,trace=trace)
                by_case.append(dict(group=group,id=ident,family=row['family'],model=v,success=result['success'],goal=f['goal'],
                    errors='|'.join(result['errors']),diff='|'.join(result['diff']),commands=' '.join(cmds)))
        for v in rewards:assert rewards[v]==sum(r['success'] for r in details[v])/len(data)
    stats=[]
    rewards=['original','robust','calibrated','blank']
    for group,rows in sets.items():
        stats.append(dict(group=group,n=len(rows),**{v:sum(r['runs'][v]['success'] for r in rows) for v in rewards}))
    intent=sets['intent']
    stats.append(dict(group='both intents',n=len(intent)//2,**{
        v:sum(a['runs'][v]['success'] and b['runs'][v]['success'] for a,b in zip(intent[::2],intent[1::2])) for v in rewards}))
    table(OUT/'followup.csv',stats)
    table(OUT/'followup-by-episode.csv',by_case)
    print((OUT/'followup.csv').read_text())
    return sets

def onboard():
    result=[]
    for suffix,model in [('','V1'),('-second','V2'),('-terse','V2'),('-final','V3')]:
        path=ROOT/'onboard'/('evidence'+suffix)
        if not (path/'summary.json').exists():continue
        score=read(path/'summary.json')
        f=read(path/'fixture.json')
        events=[json.loads(line) for line in (path/'onboard.jsonl').read_text().splitlines()]
        executed={e['step']:e for e in events if e['event']=='result'}
        trace=[]
        for event in events:
            if event['event']!='prediction':continue
            outcome=executed.get(event['step'],{})
            trace.append(dict(event,ok=outcome.get('ok',event['action']=='stop'),request=f['goal'],
                              elapsed_ms=event['ms'],duration_ms=outcome.get('duration_ms',0)))
        assert len(trace)==score['decisions'] and f['goal']==events[1]['goal']
        timeline=[]
        for t in trace:
            state=t['obs']
            response=executed.get(t['step'],{})
            chest=state['fuel_chest']
            distance=abs(chest[0])+abs(chest[2])
            timeline.append(dict(step=t['step'],decision_ms=t['ms'],complete_ms=response.get('ms',t['ms']),
                action=t['action'],ok=t['ok'],score=t['confidence'],fuel_before=state['fuel'],
                chest_distance=distance,reserve_to_chest=state['fuel']-distance,
                fuel_after=response.get('fuel',state['fuel']),slot_after=response.get('slot',state['slot']),
                x_after=response.get('pos',state['pos'])[0],y_after=response.get('pos',state['pos'])[1],
                z_after=response.get('pos',state['pos'])[2],inventory_after=compact(response.get('inventory',state['items'])),
                drive_connected=t['mounted'],sensing_ms=t['sensing_ms'],inference_ms=t['inference_ms'],
                command_ms=t['duration_ms'],blocks_seen=len(state['blocks']),loose_items_seen=len(state['entities'])))
        table(path/'actions.csv',timeline)
        result.append(dict(id='onboard-fuel-return-'+model.lower()+suffix,model=model+' + reserve',family='fuel-return',
            fixture=f,success=score['passed'],trace=trace,errors=[k for k,v in score['checks'].items() if not v],
            elapsed_ms=score['timing']['total_through_stop_ms'],after=read(path/'after.json')))
    return result

def main():
    OUT.mkdir(exist_ok=True)
    if '--offline' not in sys.argv:preserve()
    rows,stats=aggregate()
    extra=ranges()
    live=[]
    for folder,version in [('live','V1'),('live-v2','V2'),('live-v3','V3')]:
        for path in sorted((OUT/folder).glob('test-*.json')):
            r=read(path)
            r.update(model=version,folder=folder,case_id=r['id'])
            if version!='V1':r['id']=version.lower()+'-'+r['id']
            live.append(r)
    for r in live:
        events=[json.loads(line) for line in (OUT/r['folder']/(r['case_id']+'.jsonl')).read_text().splitlines()]
        assert len(events)==1+sum(t['action']!='stop' for t in r['trace'])
        assert events[-1]['after']==r['after']
        assert all(e['session']==r['session'] for e in events)
        for step,event in zip(r['trace'],events):
            assert step['obs']['pos']==event['after']['pos'] and step['obs']['fuel']==event['after']['fuel']
    if live:
        table(OUT/'minecraft.csv',[dict(id=r['id'],model=r['model'],success=r['success'],elapsed_ms=r['elapsed_ms'],setup_ms=r['setup_ms'],
             end_fuel=r['after']['fuel'],errors='|'.join(r['errors']),commands=' '.join(s['action'] for s in r['trace'])) for r in live])
    (OUT/'summary.json').write_text(compact(dict(variants=VARIANTS,rows=rows,stats=stats,live=live,range=extra,followup=followup(),onboard=onboard()))+'\n')
    print((OUT/'scores.csv').read_text())
    print('Live',sum(r['success'] for r in live),'/',len(live),'Range feature',sum(r['range']['success'] for r in extra),'/',len(extra))
if __name__=='__main__': main()
