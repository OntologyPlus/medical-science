import asyncio
from datetime import datetime, timedelta
from types import SimpleNamespace
import json
from pathlib import Path

import pytest
from fastapi import HTTPException
from conftest import auth


@pytest.mark.parametrize("path", ["/api/notebooks/1/chats", "/api/notebooks/1/ai/audio", "/api/agent/runs", "/api/search/global?query=secret", "/api/studies"])
def test_anonymous_rejected(environment, path):
    client, _, _, _ = environment
    assert client.get(path).status_code == 401


def test_cross_notebook_and_forged_identity(environment):
    client, _, tokens, _ = environment
    assert client.get('/api/notebooks/1/chats', headers={**auth(tokens, 3), 'X-User-Id':'1'}).status_code == 403
    assert client.get('/api/notebooks/1/chats', headers=auth(tokens)).status_code == 200


def test_list_and_related_queries_are_scoped(environment):
    client, dbs, tokens, _ = environment
    from app.models.monitoring import Subject
    with dbs() as db:
        db.add(Subject(id=20, study_id=2, subject_number='SECRET', arm_group='Secret drug')); db.commit()
    response = client.get('/api/agent/scopes', headers=auth(tokens))
    assert [s['id'] for s in response.json()['studies']] == [1]
    assert client.get('/api/studies/1/subjects/20', headers=auth(tokens)).status_code in (403,404)


def test_scope_revocation_is_live(environment):
    client, dbs, tokens, _ = environment
    from app.models.notebook import NotebookMember, MemberRole
    with dbs() as db:
        db.add(NotebookMember(notebook_id=1, user_id=3, role=MemberRole.readonly)); db.commit()
    assert client.get('/api/notebooks/1/chats', headers=auth(tokens,3)).status_code == 200
    with dbs() as db:
        db.query(NotebookMember).filter_by(user_id=3, notebook_id=1).delete(); db.commit()
    assert client.get('/api/notebooks/1/chats', headers=auth(tokens,3)).status_code == 403


def submit(client, tokens, key='repeat-key-1', **changes):
    body={'kind':'knowledge','scope_id':1,'question':'test','nct_ids':[],'tfl_id':None, **changes}
    return client.post('/api/agent/runs', headers={**auth(tokens), 'Idempotency-Key':key},json=body)


def test_idempotency_binding_and_scope(environment):
    client, _, tokens, _ = environment
    a=submit(client,tokens); b=submit(client,tokens)
    assert a.status_code == 202, a.text
    assert a.json()['id']==b.json()['id']
    assert submit(client,tokens,question='changed').status_code==409
    assert submit(client,tokens,key='different-key',scope_id=2).status_code==403
    assert submit(client,tokens,key='different-key',actor_id=2).status_code==422


def test_task_execution_review_and_events(environment, monkeypatch):
    client, factory, tokens, _=environment
    from app.services.rag_service import rag_service
    from app.services.agent_runtime import run_once
    monkeypatch.setattr(rag_service,'search',lambda *a,**k:[])
    run=submit(client,tokens).json()
    asyncio.run(run_once())
    detail=client.get('/api/agent/runs/'+run['id'],headers=auth(tokens)).json()
    assert detail['status']=='WAITING_REVIEW', detail
    assert [e['type'] for e in detail['events']]==['QUEUED','RUNNING','WAITING_REVIEW']
    body={'outcome':'approve','purpose':'general','reason':'Source absence correctly stated','expected_output_hash':detail['output']['output_hash']}
    assert client.post(f"/api/agent/runs/{run['id']}/review",headers=auth(tokens),json=body).status_code==403
    assert client.post(f"/api/agent/runs/{run['id']}/review",headers=auth(tokens,2),json=body).json()['status']=='SUCCEEDED'


def test_cancel_fences_worker(environment):
    client, dbs, tokens, _=environment
    from app.services.agent_runtime import claim_run, save_result
    run=submit(client,tokens).json(); claim_run('worker')
    assert client.post(f"/api/agent/runs/{run['id']}/cancel",headers=auth(tokens)).json()['status']=='CANCELLED'
    save_result(run['id'],'worker',{'answer':'late result'},0)
    assert client.get(f"/api/agent/runs/{run['id']}",headers=auth(tokens)).json()['output'] is None


def test_expired_lease_reclaimed_and_old_owner_fenced(environment):
    client, dbs, tokens, _=environment
    from app.models.agent_runtime import AgentRun
    from app.services.agent_runtime import claim_run, save_result
    run=submit(client,tokens).json(); claim_run('old')
    with dbs() as db:
        db.query(AgentRun).filter_by(id=run['id']).update({'lease_until':datetime.utcnow()-timedelta(seconds=1)});db.commit()
    assert claim_run('new')==run['id']
    save_result(run['id'],'old',{'bad':True},0)
    with dbs() as db:
        row=db.get(AgentRun,run['id']);assert row.output is None;assert row.attempts==2


@pytest.mark.parametrize('first,onset,worsened,last,window,precision,expected',[
    (None,2,None,None,None,'day','UNKNOWN'),(1,None,None,None,30,'day','UNKNOWN'),
    (2,1,None,None,30,'day','FALSE'),(2,3,None,None,30,'day','TRUE'),
    (2,1,3,None,30,'day','TRUE'),(2,4,None,3,0,'day','FALSE'),
    (2,4,None,3,None,'day','UNKNOWN'),(2,4,None,3,1,'day','TRUE'),
    (2,3,None,None,30,'month','UNKNOWN')])
def test_teae_three_valued_rules(first,onset,worsened,last,window,precision,expected):
    from app.services.clinical_statistics import teae_status
    date=lambda x:datetime(2026,1,x) if x else None
    ae=SimpleNamespace(onset_date=date(onset),worsened_at=date(worsened),onset_precision=precision)
    assert teae_status(ae,date(first),date(last),window)==expected


def test_enrollment_is_not_exposure():
    from app.services.monitoring_rules import exposure_start
    assert exposure_start(SimpleNamespace(first_visit_date=datetime.now(),enrollment_date=datetime.now())) is None


def test_safety_reference_counts_and_shared_entry_points(environment):
    _,dbs,_,_=environment
    from app.models.monitoring import Subject, AdverseEvent
    from app.models.agent_runtime import ClinicalRulePackage
    from app.services.clinical_statistics import safety_analysis, safety_trend
    from app.services.monitoring_service import monitoring_service
    from app.services.safety_engine import safety_engine
    with dbs() as db:
        db.add_all([Subject(id=1,study_id=1,subject_number='1',first_dose_date=datetime(2026,1,2)),Subject(id=2,study_id=1,subject_number='2'),Subject(id=3,study_id=1,subject_number='3',first_dose_date=datetime(2026,1,2))])
        db.add(ClinicalRulePackage(study_id=1,version='approved',definition={'post_treatment_days':30},author_id=1,approved_by=2,active=True))
        db.flush()
        db.add_all([AdverseEvent(id=1,subject_id=1,onset_precision='day',ae_name='A',onset_date=datetime(2026,1,3)),AdverseEvent(id=2,subject_id=1,onset_precision='day',ae_name='A2',onset_date=datetime(2026,1,4)),AdverseEvent(id=3,subject_id=2,onset_precision='day',ae_name='Unknown',onset_date=datetime(2026,1,3)),AdverseEvent(id=4,subject_id=3,onset_precision='day',ae_name='Pre',onset_date=datetime(2026,1,1))]);db.commit()
        x=safety_analysis(db,1)[0]
        assert x['exposed_subjects']==2 and x['teae_count']==1 and x['teae_rate']==50
        assert x['unknown_teae_events']==1
        assert safety_trend(db,1)['teae_counts']==[1]
        assert monitoring_service.get_population_safety(db,1)['teae_rate']==safety_engine.compute_population_safety(db,1)['teae_rate']==50


def test_signed_version_content_and_legacy_scheme(environment):
    _,dbs,_,_=environment
    from app.models.writing import Protocol,DocumentVersion,DocumentType
    from app.models.electronic_signature import SignatureType,ElectronicSignature,SignatureStatus
    from app.services.esig_service import esig_service
    with dbs() as db:
        db.add(Protocol(id=1,notebook_id=1,title='P'));db.add(DocumentVersion(id=1,document_type=DocumentType.protocol,document_id=1,version_number=1,content='original'));db.commit()
        a=esig_service.compute_document_hash('protocol',1,1,db)
        version=db.get(DocumentVersion,1);version.content='tampered';db.flush()
        assert esig_service.compute_document_hash('protocol',1,1,db)!=a
        with pytest.raises(ValueError):esig_service.compute_document_hash('protocol',1,None,db)
        sig=esig_service.request_signature(db,'protocol',1,1,1,'monitor',SignatureType.author,'authored')
        db.commit();esig_service.sign(db,sig.id,1,'test-password');db.commit()
        version.content='post-sign change'
        with pytest.raises(ValueError,match='immutable'):db.flush()
        db.rollback()
        from sqlalchemy import update
        db.execute(update(ElectronicSignature).where(ElectronicSignature.id==sig.id).values(hash_scheme='legacy-id-v0'));db.commit();db.expire_all()
        assert not esig_service.verify_signature_chain(db,'protocol',1,1)['content_integrity']


def test_tool_guard_payload_binding_expiration_consumption(environment):
    _,dbs,_,_=environment
    from app.services.tool_guard import tool_guard,GuardResult
    from app.models.security import ApprovalRequest,ApprovalStatus
    from app.services.controlled_tools import canonical
    with dbs() as db:
        payload={'run_id':'a','arguments':{'resource':1},'version':'1'}
        request=ApprovalRequest(tool_name='bulk_delete',user_id=1,request_payload=canonical(payload),status=ApprovalStatus.approved,expires_at=datetime.utcnow()+timedelta(hours=1));db.add(request);db.commit()
        assert tool_guard._check_approval_flow(db,1,'bulk_delete',payload).result==GuardResult.allow
        assert tool_guard._check_approval_flow(db,1,'bulk_delete',{**payload,'run_id':'b'}).result==GuardResult.requires_approval
        tool_guard.consume_approval(db,request.id,1,'bulk_delete',payload);db.commit()
        with pytest.raises(PermissionError):tool_guard.consume_approval(db,request.id,1,'bulk_delete',payload)


def test_path_prefix_and_symlink_escape(environment):
    _,_,_,path=environment
    from app.services.tool_guard import ToolGuardService,GuardResult
    from app.routers.protected_files import _safe_resolve
    base=path/'safe';base.mkdir();outside=path/'safe-other';outside.mkdir();(outside/'x').write_text('secret')
    (base/'link').symlink_to(outside/'x')
    guard=ToolGuardService(allowed_base_paths=[str(base)])
    assert guard.check_file_path(str(outside/'x')).result==GuardResult.deny
    with pytest.raises(HTTPException):_safe_resolve(str(base),'link')


def test_evidence_unique_and_no_citation_fallback():
    from app.services.rag_service import rag_service
    from app.services.evidence_service import check_claims
    result=[{'document_id':1,'document_hash':'v1','chunk_index':0,'content':'Dose 10 mg'},{'document_id':2,'document_hash':'v2','chunk_index':0,'content':'Dose 20 mg'}]
    _,sources=rag_service._build_context(result)
    assert sources[0]['evidence_id']!=sources[1]['evidence_id']
    assert sources[0]['chunk_id']!=sources[1]['chunk_id']
    assert rag_service._extract_sources('no citation',sources)==[]
    assert rag_service._extract_sources('[citation:999]',sources)==[]
    claim={'text':'Dose 99 mg','quote':'Dose 10 mg','evidence_ids':[sources[0]['evidence_id']]}
    assert not check_claims([claim],sources)[0]['checks_passed']
