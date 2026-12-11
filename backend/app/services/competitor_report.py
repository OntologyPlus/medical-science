"""Reports use actual model fields; updates are not inferred to be phase changes."""
from datetime import datetime
from collections import Counter
from app.models.competitor import Drug, ClinicalTrial, Milestone, RegulatoryInfo


def generate_monthly_report(db, disease_area, year=None, month=None):
    now=datetime.utcnow(); year=year or now.year; month=month or now.month
    start=datetime(year,month,1); end=datetime(year+1,1,1) if month==12 else datetime(year,month+1,1)
    drugs=[d for d in db.query(Drug).all() if not disease_area or any(disease_area.lower() in str(x).lower() for x in (d.indications or []))]
    ids=[d.id for d in drugs]; names={d.id:d.name for d in drugs}
    trials=db.query(ClinicalTrial).filter(ClinicalTrial.drug_id.in_(ids)).all()
    milestones=db.query(Milestone).filter(Milestone.drug_id.in_(ids),Milestone.event_date>=start,Milestone.event_date<end).all()
    regulatory=db.query(RegulatoryInfo).filter(RegulatoryInfo.drug_id.in_(ids),RegulatoryInfo.action_date>=start,RegulatoryInfo.action_date<end).all()
    return {'report_title':f'{disease_area} 竞品月度报告（{year}年{month}月）','disease_area':disease_area,'year':year,'month':month,'generated_at':now.isoformat(),
        'summary':{'drug_count':len(drugs),'trial_count':len(trials),'milestone_count':len(milestones),'phase_distribution':_count_by_field(trials,'phase'),'status_distribution':_count_by_field(trials,'status')},
        'new_trials':[{'nct_id':t.nct_number,'title':t.title,'phase':t.phase,'status':t.status,'sponsor':names[t.drug_id]} for t in trials if t.created_at and start<=t.created_at<end],
        'phase_changes':[], 'updated_trials':[{'nct_id':t.nct_number,'phase':t.phase,'updated_at':t.updated_at.isoformat()} for t in trials if t.updated_at and start<=t.updated_at<end],
        'milestones':[{'id':m.id,'drug_name':names[m.drug_id],'event':m.event_type,'date':m.event_date,'source':'internal_record'} for m in milestones],
        'target_analyses':[], 'regulatory_dynamics':[{'agency':r.agency,'date':r.action_date,'description':r.description,'drug_name':names[r.drug_id]} for r in regulatory]}


def _generate_regulatory_dynamics(disease_area):
    return []


def generate_target_report(db, target_name):
    drugs=db.query(Drug).filter(Drug.target==target_name).all();ids=[d.id for d in drugs];names={d.id:d.name for d in drugs}
    trials=db.query(ClinicalTrial).filter(ClinicalTrial.drug_id.in_(ids)).all()
    ms=db.query(Milestone).filter(Milestone.drug_id.in_(ids)).order_by(Milestone.event_date.desc()).limit(20).all()
    return {'target_name':target_name,'mechanism':'','drug_count':len(drugs),'trial_count':len(trials),
        'drugs':[{'id':d.id,'name':d.name,'manufacturer':d.manufacturer,'phase':d.phase,'indications':d.indications} for d in drugs],
        'milestones':[{'drug_name':names[m.drug_id],'event':m.event_type,'date':m.event_date,'source':'internal_record'} for m in ms],
        'phase_distribution':_count_by_field(trials,'phase'),'status_distribution':_count_by_field(trials,'status')}


def _count_by_field(items, field):
    return dict(Counter(getattr(item,field).value if hasattr(getattr(item,field,None),'value') else getattr(item,field) for item in items if getattr(item,field,None)))
