import asyncio
from datetime import datetime, timedelta
from types import SimpleNamespace
import importlib

import pytest
from conftest import auth


def test_rag_filters_before_search_and_rechecks_results(environment, monkeypatch):
    _,dbs,_,_=environment
    from app.models.document import Document
    from app.models.user import User
    from app.services.security_scope import current_scope,build_scope
    module=importlib.import_module('app.services.rag_service')
    with dbs() as db:
        db.add_all([Document(id=1,notebook_id=1,filename='A',content_hash='v1',approved_content_hash='v1',classification='general',approved_for_ai=True),
                    Document(id=2,notebook_id=2,filename='Secret',content_hash='v2',approved_content_hash='v2',classification='general',approved_for_ai=True),
                    Document(id=3,notebook_id=1,filename='Unapproved',content_hash='v3',classification='general',approved_for_ai=False),
                    Document(id=4,notebook_id=1,study_id=1,filename='Unblinded',content_hash='v4',approved_content_hash='v4',classification='clinical_unblinded',approved_for_ai=True)])
        db.commit();scope=build_scope(db,db.get(User,1))
    captured=[]
    def search(**kwargs):
        captured.append(kwargs['document_ids'])
        return [{'_id':'a','_source':{'document_id':1,'notebook_id':1,'document_hash':'v1','content':'Allowed','chunk_index':0}},
                {'_id':'b','_source':{'document_id':2,'notebook_id':2,'document_hash':'v2','content':'Secret','chunk_index':0}}]
    monkeypatch.setattr(module.embedding_service,'is_configured',lambda:False)
    monkeypatch.setattr(module.es_client,'keyword_search',search)
    token=current_scope.set(scope)
    try:
        rows=module.rag_service.search('test')
        assert captured==[[1]]
        assert [r['content'] for r in rows]==['Allowed']
    finally:current_scope.reset(token)


def test_rule_approval_is_independent_and_monitoring_requires_it(environment):
    client,_,tokens,_=environment
    body={'version':'v1','post_treatment_days':30,'protocol_version':'P1','ctcae_version':'5.0','meddra_version':'28.0'}
    proposal=client.post('/api/agent/studies/1/rules',headers=auth(tokens),json=body)
    assert proposal.status_code==200,proposal.text
    rid=proposal.json()['id']
    path=f'/api/agent/studies/1/rules/{rid}/approve'
    assert client.post(path,headers=auth(tokens)).status_code==403
    assert client.post(path,headers=auth(tokens,2)).status_code==200
    result=client.post('/api/agent/runs',headers={**auth(tokens),'Idempotency-Key':'monitoring-1'},json={'kind':'monitoring','scope_id':1})
    assert result.status_code==202,result.text
    assert result.json()['context']['rule_version']=='v1'


def test_model_budget_survives_retries_and_records_usage(environment,monkeypatch):
    client,dbs,tokens,_=environment
    from app.services.agent_runtime import claim_run
    from app.models.agent_runtime import AgentRun
    from app.models.user import User
    from app.models.ai_call_record import AiCallRecord
    from app.services.security_scope import current_scope,build_scope
    from app.services.model_gateway import ModelBudget,model_budget
    from app.services.llm_service import llm_service
    from app.config import settings
    response=client.post('/api/agent/runs',headers={**auth(tokens),'Idempotency-Key':'budget-test'},json={'kind':'knowledge','scope_id':1,'question':'test'})
    run_id=response.json()['id'];claim_run('worker')
    with dbs() as db:scope=build_scope(db,db.get(User,1))
    token=current_scope.set(scope); budget_token=model_budget.set(ModelBudget(run_id,1,lease_owner='worker'))
    monkeypatch.setattr(settings,'llm_api_key','test-not-a-real-key')
    fake=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='ok'))],usage=SimpleNamespace(prompt_tokens=100,completion_tokens=20))
    monkeypatch.setattr(llm_service.client.chat.completions,'create',lambda **kwargs:fake)
    try:
        assert llm_service.chat(messages=[{'role':'user','content':'REDACT-ME'}])=='ok'
        # A fresh in-memory budget cannot reset the database reservation.
        model_budget.set(ModelBudget(run_id,1,lease_owner='worker'))
        with pytest.raises(RuntimeError,match='budget exhausted'):llm_service.chat(messages=[{'role':'user','content':'again'}])
        with dbs() as db:
            row=db.query(AiCallRecord).filter_by(session_id=run_id).one()
            assert row.input_tokens==100 and row.output_tokens==20 and row.status=='SUCCESS'
            assert 'REDACT-ME' not in row.request_summary
            assert db.get(AgentRun,run_id).checkpoint['calls']==1
    finally:model_budget.reset(budget_token);current_scope.reset(token)


def test_soft_delete_preserves_evidence_file(environment,monkeypatch):
    _,dbs,_,path=environment
    from app.models.document import Document
    from app.services.document_service import DocumentService
    module=importlib.import_module('app.services.document_service')
    monkeypatch.setattr(module.es_client,'delete_by_document',lambda *a:None)
    file=path/'retained.txt';file.write_text('Evidence')
    with dbs() as db:
        db.add(Document(id=10,notebook_id=1,filename='retained.txt',file_path=str(file)));db.commit()
        assert DocumentService().delete_document(db,10)
        assert file.exists() and db.get(Document,10).is_deleted
        assert DocumentService().get_document(db,10) is None


def test_binary_hash_does_not_decode_away_byte_differences():
    from app.services.document_service import DocumentService
    svc=DocumentService()
    assert svc._compute_content_hash(b'\xff',1)!=svc._compute_content_hash(b'\xfe',1)


def test_ctcae_cannot_infer_death_from_lab_magnitude():
    from app.services.ctcae_engine import compute_grade
    from app.services.monitoring_service import monitoring_service
    assert compute_grade('ALT',840,reference_high=40)==4
    assert compute_grade('ALT',800,reference_high=40)==3
    assert compute_grade('ALT',840,reference_low=40) is None
    assert monitoring_service.calculate_ctcae_grade('ALT',840,reference_high=40)==4


def test_statistical_entry_points_match_independent_reference():
    from scipy.stats import ttest_ind
    from app.services.monitoring_service import monitoring_service
    from app.services.efficacy_engine import _t_test
    from app.services.clinical_statistics import wilson
    a=[1,2,4,5];b=[2,5,6,8,9]
    expected=float(ttest_ind(a,b,equal_var=False).pvalue)
    assert abs(monitoring_service._t_test(a,b)-expected)<1e-12
    assert abs(_t_test(a,b)-expected)<1e-12
    assert wilson(0,10)[1]>0
    assert wilson(10,10)[0]<1
    assert wilson(0,0)==[None,None]
