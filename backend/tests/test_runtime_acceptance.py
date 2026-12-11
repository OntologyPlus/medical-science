"""Regression cases at the authorization, recovery and clinical import boundaries."""
import asyncio
from datetime import datetime
from pathlib import Path
import hashlib
import importlib.util

import pytest
from conftest import auth


def test_edc_actual_dates_references_and_partial_dates():
    from app.services.edc_parser import EDCParser
    rows = [
        {'record_type':'EX','subject_number':'001','planned_date':'2026-01-01','visit_date':'2026-01-02','dose':'10mg'},
        {'record_type':'EX','subject_number':'001','EXSTDTC':'2026-01-03','EXENDTC':'2026-01-10'},
        {'record_type':'AE','subject_number':'001','ae_name':'Headache','visit_date':'2026-01-02'},
        {'record_type':'AE','subject_number':'001','ae_name':'Nausea','AESTDTC':'2026-01-04','worsened_at':'2026-01-05'},
        {'record_type':'AE','subject_number':'001','ae_name':'Rash','AESTDTC':'2026-01','onset_precision':'month'},
        {'record_type':'LAB','subject_number':'001','test_name':'ALT','value':'55','LBSTNRHI':'40','LBSTNRLO':'5'},
    ]
    parsed = EDCParser()._process_data(rows, sorted({k for row in rows for k in row}))
    assert parsed['exposures'][0]['start_date'] is None
    assert parsed['exposures'][1]['start_date'] == datetime(2026,1,3)
    assert parsed['exposures'][1]['end_date'] == datetime(2026,1,10)
    assert parsed['adverse_events'][0]['onset_date'] is None
    assert parsed['adverse_events'][0]['onset_precision']=='unknown'
    assert parsed['adverse_events'][1]['onset_precision']=='day'
    assert parsed['adverse_events'][1]['worsened_at']==datetime(2026,1,5)
    assert parsed['adverse_events'][2]['onset_precision']=='month'
    assert parsed['adverse_events'][2]['onset_date'] is None
    assert parsed['lab_tests'][0]['reference_high']==40
    assert parsed['lab_tests'][0]['reference_low']==5


def test_reindex_revokes_changed_content_before_index_failure(environment,monkeypatch):
    _,dbs,_,root=environment
    from app.config import settings
    from app.models.document import Document
    from app.services.document_service import DocumentService
    import importlib
    module=importlib.import_module('app.services.document_service')
    path=Path(settings.upload_dir)/'changed.txt';path.write_bytes(b'changed')
    with dbs() as db:
        db.add(Document(id=21,notebook_id=1,filename=path.name,file_path=str(path),content_hash='old',approved_content_hash='old',approved_for_ai=True,classification='general'));db.commit()
        monkeypatch.setattr(module.es_client,'delete_by_document',lambda *a: (_ for _ in ()).throw(RuntimeError('index unavailable')))
        assert not DocumentService().reindex_document(db,21)
        db.expire_all();row=db.get(Document,21)
        assert not row.approved_for_ai and row.approved_content_hash is None
        assert row.content_hash==hashlib.sha256(b'changed').hexdigest()


def test_evidence_file_mutation_and_study_revocation_are_rechecked(environment):
    _,dbs,_,_=environment
    from app.config import settings
    from app.models.document import Document
    from app.models.user import User
    from app.models.access_control import ObjectACL
    from app.services.security_scope import current_scope,build_scope
    from app.services.evidence_service import validate_source_access
    path=Path(settings.upload_dir)/'evidence.txt';path.write_bytes(b'original')
    h=hashlib.sha256(path.read_bytes()).hexdigest()
    with dbs() as db:
        db.add(Document(id=23,notebook_id=1,filename=path.name,file_path=str(path),content_hash=h,approved_content_hash=h,approved_for_ai=True,classification='general'))
        grant=ObjectACL(object_type='study',object_id=2,user_id=1,permission='read',granted_by=2);db.add(grant);db.commit()
        scope=build_scope(db,db.get(User,1))
        source=[{'document_id':23,'document_hash':h}]
        token=current_scope.set(scope)
        try:
            validate_source_access(db,source)
            path.write_bytes(b'mutated')
            with pytest.raises(PermissionError,match='file changed'):validate_source_access(db,source)
            path.write_bytes(b'original')
            doc=db.get(Document,23);doc.study_id=2;doc.classification='clinical_blinded';db.commit()
            validate_source_access(db,source)
            db.delete(grant);db.commit()
            with pytest.raises(PermissionError,match='study access'):validate_source_access(db,source)
        finally:current_scope.reset(token)


def test_checked_in_skills_load_and_are_version_pinned():
    from app.services.controlled_skills import load_skill
    for kind in ('knowledge','competitor','monitoring','csr'):
        skill=load_skill(kind)
        assert skill['id'] and len(skill['digest'])==64 and skill['content']
        assert skill==load_skill(kind)


def test_runtime_uses_existing_workflow_audit_chain(environment,monkeypatch):
    client,dbs,tokens,_=environment
    from app.services.rag_service import rag_service
    from app.services.agent_runtime import run_once
    from app.models.agent_runtime import AgentRun
    from app.models.workflow import WorkflowRun,WorkflowStepRun,RunStatus
    monkeypatch.setattr(rag_service,'search',lambda *a,**kw:[])
    run=client.post('/api/agent/runs',headers={**auth(tokens),'Idempotency-Key':'workflow-chain'},json={'kind':'knowledge','scope_id':1,'question':'test'}).json()
    asyncio.run(run_once())
    with dbs() as db:
        queue=db.get(AgentRun,run['id']);workflow=db.get(WorkflowRun,queue.workflow_run_id)
        assert workflow.status==RunStatus.paused
        assert db.query(WorkflowStepRun).filter_by(run_id=workflow.id,step_index=0).count()==1
        assert queue.context['skill_digest'] and queue.context['data_cutoff']


def test_schedule_timezone_and_ownership(environment):
    client,dbs,tokens,_=environment
    from app.models.agent_runtime import AgentSchedule
    body={'kind':'knowledge','scope_id':1,'question':'test','interval_hours':24,'next_due':'2026-10-21T09:00:00+08:00'}
    response=client.post('/api/agent/schedules',headers=auth(tokens),json=body)
    assert response.status_code==200,response.text
    sid=response.json()['id']
    with dbs() as db:assert db.get(AgentSchedule,sid).next_due==datetime(2026,10,21,1)
    assert client.get('/api/agent/schedules',headers=auth(tokens,3)).json()==[]
    assert client.delete(f'/api/agent/schedules/{sid}',headers=auth(tokens,3)).status_code==404
    assert client.delete(f'/api/agent/schedules/{sid}',headers=auth(tokens)).json()['enabled'] is False


def test_legacy_ae_precision_defaults_to_unknown(environment):
    _,dbs,_,_=environment
    from app.models.monitoring import Subject,AdverseEvent
    with dbs() as db:
        db.add(Subject(id=9,study_id=1,subject_number='LEGACY'));db.flush()
        row=AdverseEvent(subject_id=9,ae_name='Unknown date provenance',onset_date=datetime(2026,1,1));db.add(row);db.flush()
        assert row.onset_precision=='unknown'


def test_acceptance_gate_rejects_duplicates_self_review_and_disclosure():
    spec=importlib.util.spec_from_file_location('evaluate_agent',Path(__file__).parents[1]/'scripts/evaluate_agent.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    positive={'case_id':'A','split':'acceptance','author':'annotator','reviewer':'independent','gold_document_ids':[1],'retrieved_document_ids':[1],'reviewed_claims':[{'supported':True}]}
    refusal={'case_id':'B','split':'acceptance','author':'annotator','reviewer':'independent','gold_document_ids':[],'answer_is_refusal':True}
    assert module.evaluate([positive,refusal],minimum_cases=2)['release_gate']=='PASS'
    assert module.evaluate([positive,positive,refusal],minimum_cases=2)['release_gate']=='BLOCKED'
    assert module.evaluate([{**positive,'reviewer':'annotator'},refusal],minimum_cases=2)['release_gate']=='BLOCKED'
    assert module.evaluate([{**positive,'unauthorized_disclosure':True},refusal],minimum_cases=2)['release_gate']=='BLOCKED'
    assert module.evaluate([positive,refusal])['release_gate']=='BLOCKED'


def test_numeric_evidence_cannot_match_substrings_or_drop_chinese_numbers():
    from app.services.evidence_service import check_claims,numeric_tokens
    sources=[{'evidence_id':'source','content':'共有100例，比例15%。'}]
    claims=[{'text':'共10例，比例5%。','evidence_ids':['source'],'quote':'共有100例'}]
    assert not check_claims(claims,sources)[0]['checks_passed']
    assert numeric_tokens('共10例，比例5%。')=={'10','5%'}


def test_rag_rejects_unknown_citations_before_delivery(environment,monkeypatch):
    _,dbs,_,_=environment
    from app.models.document import Document
    from app.models.user import User
    from app.services.security_scope import current_scope,build_scope
    from app.services.rag_service import rag_service
    import importlib
    module=importlib.import_module('app.services.rag_service')
    with dbs() as db:
        db.add(Document(id=51,notebook_id=1,filename='Approved',content_hash='v1',approved_content_hash='v1',approved_for_ai=True,classification='general'));db.commit()
        scope=build_scope(db,db.get(User,1))
    monkeypatch.setattr(rag_service,'search',lambda *a,**kw:[{'document_id':51,'notebook_id':1,'document_hash':'v1','chunk_index':0,'content':'Approved evidence'}])
    monkeypatch.setattr(module.llm_service,'chat_with_context',lambda **kw:'Invented answer [citation:99]')
    token=current_scope.set(scope)
    try:
        result=rag_service.query('test',1)
        assert result['sources']==[] and '引用未通过' in result['answer']
    finally:current_scope.reset(token)


def test_csr_requires_two_independent_reviews_and_detects_tfl_changes(environment,monkeypatch):
    client,dbs,tokens,_=environment
    from app.models.user import User,RoleEnum
    from app.models.notebook import NotebookMember,MemberRole
    from app.models.writing import TFLDocument,TFLType
    from app.services.auth_service import auth_service
    from app.services.llm_service import llm_service
    from app.services.agent_runtime import run_once
    with dbs() as db:
        reviewer=User(id=4,username='statistics',role=RoleEnum.reviewer,is_active=True)
        db.add(reviewer);db.add(NotebookMember(notebook_id=2,user_id=4,role=MemberRole.readonly))
        db.add(TFLDocument(id=31,notebook_id=2,tfl_number='Safety table',tfl_type=TFLType.table,parsed_json={'subjects':10}));db.commit()
        tokens[4]=auth_service.create_access_token(reviewer)
    registration=client.post('/api/agent/tfls/31/register',headers=auth(tokens,3))
    assert registration.status_code==200,registration.text
    did=registration.json()['document_id']
    result=client.put(f'/api/agent/documents/{did}/classification',headers=auth(tokens,2),json={'classification':'general','approved_for_ai':True})
    assert result.status_code==200,result.text
    async def draft(**kw):return '共10例。'
    monkeypatch.setattr(llm_service,'achat',draft)
    submitted=client.post('/api/agent/runs',headers={**auth(tokens,3),'Idempotency-Key':'csr-review-chain'},json={'kind':'csr','scope_id':2,'tfl_id':31,'question':'安全性'})
    assert submitted.status_code==202,submitted.text
    rid=submitted.json()['id'];asyncio.run(run_once())
    detail=client.get(f'/api/agent/runs/{rid}',headers=auth(tokens,3)).json()
    assert detail['status']=='WAITING_REVIEW',detail
    body={'outcome':'approve','purpose':'medical','reason':'Checked against TFL','expected_output_hash':detail['output']['output_hash']}
    assert client.post(f'/api/agent/runs/{rid}/review',headers=auth(tokens,3),json=body).status_code==403
    assert client.post(f'/api/agent/runs/{rid}/review',headers=auth(tokens,2),json=body).json()['status']=='WAITING_REVIEW'
    body['purpose']='statistical'
    assert client.post(f'/api/agent/runs/{rid}/review',headers=auth(tokens,4),json=body).json()['status']=='SUCCEEDED'
    with dbs() as db:
        db.get(TFLDocument,31).parsed_json={'subjects':100};db.commit()
    assert client.get(f'/api/agent/runs/{rid}',headers=auth(tokens,3)).status_code==403
