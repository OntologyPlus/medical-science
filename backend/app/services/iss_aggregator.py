"""ISS reuses the same approved safety calculation as monitoring."""
from app.models.monitoring import Study
from app.services.clinical_statistics import safety_analysis


def iss_tables(db, disease_area=None):
    q = db.query(Study)
    if disease_area:
        q = q.filter(Study.disease_area == disease_area)
    rows = []
    pooled = {k: 0 for k in ('studies', 'subjects', 'exposed', 'teae', 'sae', 'trae', 'aesi')}
    for study in q.all():
        result = safety_analysis(db, study.id)[0]
        rows.append({'study_id': study.id, 'study_name': study.name, 'protocol_id': study.protocol_id,
                     'disease_area': study.disease_area, 'n_subjects': result['total_subjects'],
                     'n_exposed': result['exposed_subjects'], 'rule_version': result['rule_version'],
                     'unknown_teae_events': result['unknown_teae_events'],
                     **{name+'_n': result[name+'_count'] for name in ('teae','sae','trae','aesi')},
                     **{name+'_rate': result[name+'_rate'] for name in ('teae','sae','trae')}})
        pooled['studies'] += 1
        pooled['subjects'] += result['total_subjects']
        pooled['exposed'] += result['exposed_subjects']
        for name in ('teae','sae','trae','aesi'):
            pooled[name] += result[name+'_count']
    for name in ('teae','sae','trae'):
        pooled[name+'_rate'] = round(pooled[name]/pooled['exposed']*100, 1) if pooled['exposed'] and all(r['rule_version'] for r in rows) else None
    return {'source':'monitoring_ae_tables','note':'实际给药分母；跨试验仍需术语版本和人群可合并性复核',
            'pooled':pooled,'by_study':rows,'pt_top20':[]}
