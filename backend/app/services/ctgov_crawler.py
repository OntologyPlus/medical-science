import logging
import time
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field

import requests
from sqlalchemy.orm import Session

from app.models.competitor import (
    Drug, ClinicalTrial, Milestone, RegulatoryInfo,
    DrugPhase, TrialStatus, MilestoneEventType, Region, Agency,
    RegulatoryActionType,
)

logger = logging.getLogger(__name__)

API_BASE = "https://clinicaltrials.gov/api/v2/studies"


@dataclass
class RateLimiter:
    max_requests: int = 10
    time_window: float = 1.0
    _requests: list = field(default_factory=list, repr=False)

    def wait_if_needed(self):
        now = time.time()
        self._requests = [t for t in self._requests if now - t < self.time_window]
        if len(self._requests) >= self.max_requests:
            wait_time = self.time_window - (now - self._requests[0])
            if wait_time > 0:
                time.sleep(wait_time)
        self._requests.append(time.time())


class CTGovCrawler:
    def __init__(
        self,
        timeout: float = 30.0,
        max_retries: int = 3,
        retry_delay: float = 2.0,
        rate_limit: int = 10,
    ):
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.rate_limiter = RateLimiter(max_requests=rate_limit)
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/json",
            "User-Agent": "ai-kg-ctgov-crawler/1.0",
        })

    def _request_with_retry(
        self,
        url: str,
        params: Optional[dict] = None,
    ) -> Optional[dict]:
        self.rate_limiter.wait_if_needed()
        last_error = None

        for attempt in range(self.max_retries):
            try:
                response = self.session.get(
                    url,
                    params=params,
                    timeout=self.timeout,
                )
                response.raise_for_status()
                return response.json()
            except requests.exceptions.Timeout as e:
                last_error = e
                logger.warning(f"Request timeout (attempt {attempt + 1}/{self.max_retries}): {url}")
            except requests.exceptions.HTTPError as e:
                if response.status_code == 429:
                    wait_time = self.retry_delay * (2 ** attempt)
                    logger.warning(f"Rate limited, waiting {wait_time}s before retry")
                    time.sleep(wait_time)
                    continue
                last_error = e
                logger.error(f"HTTP error (attempt {attempt + 1}/{self.max_retries}): {e}")
            except requests.exceptions.RequestException as e:
                last_error = e
                logger.error(f"Request error (attempt {attempt + 1}/{self.max_retries}): {e}")

            if attempt < self.max_retries - 1:
                time.sleep(self.retry_delay * (2 ** attempt))

        logger.error(f"All {self.max_retries} attempts failed for {url}: {last_error}")
        return None

    def search_trials(
        self,
        condition: str,
        intervention: Optional[str] = None,
        phase: Optional[str] = None,
        location: Optional[str] = None,
        status: Optional[str] = None,
        page_size: int = 100,
        page_token: Optional[str] = None,
    ) -> list[dict]:
        params = {
            "query.cond": condition,
            "pageSize": min(page_size, 1000),
            "format": "json",
        }

        if intervention:
            params["query.intr"] = intervention
        if phase:
            phase_value = phase.upper().replace("PHASE ", "PHASE")
            phase_mapping = {
                "PHASE1": "EARLY_PHASE1",
                "PHASE2": "PHASE2",
                "PHASE3": "PHASE3",
                "PHASE4": "PHASE4",
            }
            params["filter.phases"] = phase_mapping.get(phase_value, phase_value)
        if location:
            params["query.locn"] = location
        if status:
            status_mapping = {
                "recruiting": "RECRUITING",
                "active": "ACTIVE_NOT_RECRUITING",
                "completed": "COMPLETED",
                "terminated": "TERMINATED",
            }
            params["filter.overallStatus"] = status_mapping.get(status, status.upper())
        if page_token:
            params["pageToken"] = page_token

        data = self._request_with_retry(API_BASE, params)
        if not data:
            return []

        studies = data.get("studies", [])
        next_page = data.get("nextPageToken")

        results = []
        for study in studies:
            normalized = self._normalize_study(study)
            results.append(normalized)

        if next_page and len(results) < page_size:
            next_page_results = self.search_trials(
                condition=condition,
                intervention=intervention,
                phase=phase,
                location=location,
                status=status,
                page_size=page_size - len(results),
                page_token=next_page,
            )
            results.extend(next_page_results)

        return results

    def fetch_trial_detail(self, nct_id: str) -> dict:
        params = {
            "query.ids": nct_id,
            "format": "json",
        }

        data = self._request_with_retry(API_BASE, params)
        if not data:
            return {}

        studies = data.get("studies", [])
        if not studies:
            return {}

        return self._normalize_study(studies[0])

    def extract_trial_results(self, nct_id: str) -> dict:
        detail = self.fetch_trial_detail(nct_id)
        if not detail:
            return {}

        results_section = detail.get("results_section", {})
        if not results_section:
            return {
                "nct_id": nct_id,
                "has_results": False,
                "message": "No results available for this trial",
            }

        outcomes_module = results_section.get("outcomesModule", {})
        adverse_events_module = results_section.get("adverseEventsModule", {})
        baseline_module = results_section.get("baselineModule", {})

        def _outcome_payload(outcome: dict) -> dict:
            measure = outcome.get("measure")
            payload = {
                "measure": measure,
                "title": measure,
                "description": outcome.get("description"),
                "time_frame": outcome.get("timeFrame"),
                "timeframe": outcome.get("timeFrame"),
                "units": outcome.get("unitOfMeasure"),
                "population": outcome.get("population") or outcome.get("reportingGroups"),
                "denominator": outcome.get("denomCountAnalyzed") or outcome.get("denomUnitsAnalyzed"),
            }
            results_data = outcome.get("results", [])
            if results_data:
                payload["results"] = self._extract_outcome_results(results_data)
            return payload

        primary_outcomes = [_outcome_payload(o) for o in outcomes_module.get("primaryOutcomes", [])]
        secondary_outcomes = [_outcome_payload(o) for o in outcomes_module.get("secondaryOutcomes", [])]

        adverse_events = {
            "serious_events": self._extract_adverse_events(
                adverse_events_module.get("seriousEvents", [])
            ),
            "other_events": self._extract_adverse_events(
                adverse_events_module.get("otherEvents", [])
            ),
            "event_counts": adverse_events_module.get("eventCounts", []),
        }

        baseline_characteristics = {}
        if baseline_module:
            baseline_characteristics = {
                "group_count": len(baseline_module.get("groups", [])),
                "characteristics": [
                    {
                        "measure": c.get("measure"),
                        "description": c.get("description"),
                        "categories": c.get("categories", []),
                    }
                    for c in baseline_module.get("characteristics", [])
                ],
            }

        return {
            "nct_id": nct_id,
            "has_results": True,
            "primary_outcomes": primary_outcomes,
            "secondary_outcomes": secondary_outcomes,
            "adverse_events": adverse_events,
            "baseline_characteristics": baseline_characteristics,
            "participant_flow": results_section.get("participantFlowModule", {}),
        }

    def download_protocol_sap(self, nct_id: str) -> dict:
        detail = self.fetch_trial_detail(nct_id)
        if not detail:
            return {
                "nct_id": nct_id,
                "message": "Trial not found",
                "protocol_links": [],
                "sap_links": [],
            }

        results_section = detail.get("results_section", {})
        references = results_section.get("referencesModule", {})

        protocol_links = []
        sap_links = []
        document_links = []

        for ref in references.get("references", []):
            link_info = {
                "type": ref.get("type"),
                "citation": ref.get("citation"),
                "pmid": ref.get("pmid"),
                "doi": ref.get("doi"),
            }

            if ref.get("type") == "PROTOCOL":
                protocol_links.append(link_info)
            elif ref.get("type") == "SAP":
                sap_links.append(link_info)
            else:
                document_links.append(link_info)

        derived_protocol_links = self._extract_protocol_links(detail)
        protocol_links.extend(derived_protocol_links)

        return {
            "nct_id": nct_id,
            "title": detail.get("title"),
            "protocol_links": protocol_links,
            "sap_links": sap_links,
            "additional_links": document_links,
            "protocol_text": detail.get("protocol_section", {}),
        }

    def save_to_database(self, db: Session, trial_data: dict) -> int:
        nct_id = trial_data.get("nct_id")
        if not nct_id:
            logger.error("Cannot save trial without nct_id")
            return 0

        existing_trial = (
            db.query(ClinicalTrial)
            .filter(ClinicalTrial.nct_number == nct_id)
            .first()
        )

        phase_value = None
        if trial_data.get("phase"):
            try:
                phase_value = DrugPhase(trial_data["phase"])
            except ValueError:
                logger.warning(f"Invalid phase value: {trial_data['phase']}")

        status_value = None
        if trial_data.get("status"):
            try:
                status_value = TrialStatus(trial_data["status"])
            except ValueError:
                logger.warning(f"Invalid status value: {trial_data['status']}")

        start_date = self._parse_date(trial_data.get("start_date"))
        completion_date = self._parse_date(trial_data.get("completion_date"))

        if existing_trial:
            existing_trial.title = trial_data.get("title", existing_trial.title)
            existing_trial.phase = phase_value or existing_trial.phase
            existing_trial.design = trial_data.get("design", existing_trial.design)
            existing_trial.enrollment_count = trial_data.get(
                "enrollment_count", existing_trial.enrollment_count
            )
            existing_trial.primary_endpoints = trial_data.get(
                "primary_endpoints", existing_trial.primary_endpoints
            )
            existing_trial.secondary_endpoints = trial_data.get(
                "secondary_endpoints", existing_trial.secondary_endpoints
            )
            existing_trial.inclusion_criteria = trial_data.get(
                "inclusion_criteria", existing_trial.inclusion_criteria
            )
            existing_trial.exclusion_criteria = trial_data.get(
                "exclusion_criteria", existing_trial.exclusion_criteria
            )
            existing_trial.start_date = start_date or existing_trial.start_date
            existing_trial.completion_date = completion_date or existing_trial.completion_date
            existing_trial.status = status_value or existing_trial.status
            existing_trial.results_available = trial_data.get(
                "results_available", existing_trial.results_available
            )
            db.commit()
            db.refresh(existing_trial)
            logger.info(f"Trial updated in database: {nct_id}")
            return existing_trial.id
        else:
            new_trial = ClinicalTrial(
                drug_id=trial_data.get("drug_id", 0),
                nct_number=nct_id,
                title=trial_data.get("title", ""),
                phase=phase_value,
                design=trial_data.get("design"),
                enrollment_count=trial_data.get("enrollment_count"),
                primary_endpoints=trial_data.get("primary_endpoints"),
                secondary_endpoints=trial_data.get("secondary_endpoints"),
                inclusion_criteria=trial_data.get("inclusion_criteria"),
                exclusion_criteria=trial_data.get("exclusion_criteria"),
                start_date=start_date,
                completion_date=completion_date,
                status=status_value,
                results_available=trial_data.get("results_available", False),
            )
            db.add(new_trial)
            db.commit()
            db.refresh(new_trial)
            logger.info(f"Trial saved to database: {nct_id}")
            return new_trial.id

    def get_or_create_competitor(
        self, db: Session, disease_area: str, drug_name: str
    ) -> int:
        drug = (
            db.query(Drug)
            .filter(Drug.name.ilike(f"%{drug_name}%"))
            .first()
        )

        if drug:
            logger.info(f"Found existing competitor drug: {drug.name} (id={drug.id})")
            return drug.id

        indications = [disease_area] if disease_area else []

        new_drug = Drug(
            name=drug_name,
            name_en=drug_name,
            indications=indications,
            description=f"Competitor drug for {disease_area}",
        )
        db.add(new_drug)
        db.commit()
        db.refresh(new_drug)
        logger.info(f"Created new competitor drug: {drug_name} (id={new_drug.id})")
        return new_drug.id

    def _normalize_study(self, study: dict) -> dict:
        protocol = study.get("protocolSection", {})

        identification = protocol.get("identificationModule", {})
        conditions = protocol.get("conditionsModule", {})
        design = protocol.get("designModule", {})
        status_info = protocol.get("statusModule", {})
        eligibility = protocol.get("eligibilityModule", {})
        outcomes = protocol.get("outcomesModule", {})
        results = study.get("resultsSection", {})

        return {
            "nct_id": identification.get("nctId"),
            "title": identification.get("briefTitle"),
            "official_title": identification.get("officialTitle"),
            "condition": conditions.get("conditions", []),
            "intervention": self._extract_interventions(protocol),
            "phase": self._map_phase(design.get("phases")),
            "status": self._map_status(status_info.get("overallStatus")),
            "design": {
                "intervention_model": design.get("interventionModel"),
                "primary_purpose": design.get("primaryPurpose"),
                "masking": design.get("maskingInfo", {}),
                "enrollment": design.get("enrollmentCount", {}).get("count"),
            },
            "enrollment_count": design.get("enrollmentCount", {}).get("count"),
            "primary_endpoints": self._extract_endpoints(
                outcomes.get("primaryOutcomes", [])
            ),
            "secondary_endpoints": self._extract_endpoints(
                outcomes.get("secondaryOutcomes", [])
            ),
            "inclusion_criteria": eligibility.get("eligibilityCriteria"),
            "start_date": self._parse_date(
                status_info.get("startDateStruct", {}).get("date")
            ),
            "completion_date": self._parse_date(
                status_info.get("completionDateStruct", {}).get("date")
            ),
            "results_available": bool(results),
            "results_section": results,
            "sponsor": identification.get("organization", {}).get("name"),
            "locations": protocol.get("contactsLocationsModule", {}).get(
                "locations", []
            ),
        }

    def _extract_interventions(self, protocol: dict) -> list[dict]:
        arms_int = protocol.get("armsInterventionsModule", {})
        interventions = arms_int.get("interventions", [])
        return [
            {
                "type": intr.get("type"),
                "name": intr.get("name"),
                "description": intr.get("description"),
            }
            for intr in interventions
        ]

    def _extract_endpoints(self, outcomes: list) -> list[dict]:
        return [
            {
                "measure": o.get("measure"),
                "description": o.get("description"),
                "time_frame": o.get("timeFrame"),
            }
            for o in outcomes
        ]

    def _extract_outcome_results(self, results_data: list) -> list[dict]:
        extracted = []
        for result in results_data:
            result_data = {
                "group_id": result.get("groupId"),
                "group_title": result.get("groupTitle"),
                "measure": result.get("measure"),
                "stat_class": result.get("statClass"),
            }

            param_values = result.get("paramValue", [])
            if param_values:
                result_data["param_values"] = param_values

            dispersion_values = result.get("dispersionValue", [])
            if dispersion_values:
                result_data["dispersion_values"] = dispersion_values

            p_values = result.get("pValue", [])
            if p_values:
                result_data["p_values"] = p_values

            extracted.append(result_data)
        return extracted

    def _extract_adverse_events(self, events: list) -> list[dict]:
        return [
            {
                "term": event.get("term"),
                "organ_system": event.get("organSystem"),
                "subjects_affected": event.get("numSubjectsAffected"),
                "subjects_at_risk": event.get("numAtRisk"),
                "events": event.get("numEvents"),
                "deaths": event.get("numDeaths"),
                "severity": event.get("severity"),
            }
            for event in events
        ]

    def _extract_protocol_links(self, detail: dict) -> list[dict]:
        links = []
        results_section = detail.get("results_section", {})
        references = results_section.get("referencesModule", {})

        for ref in references.get("references", []):
            if ref.get("type") == "PROTOCOL":
                links.append({
                    "type": "protocol",
                    "citation": ref.get("citation"),
                    "pmid": ref.get("pmid"),
                    "doi": ref.get("doi"),
                    "url": ref.get("url"),
                })

        return links

    @staticmethod
    def _map_phase(phases: Optional[list]) -> Optional[str]:
        if not phases:
            return None
        phase_map = {
            "EARLY_PHASE1": "IND",
            "PHASE1": "I",
            "PHASE2": "II",
            "PHASE3": "III",
            "PHASE4": "approved",
        }
        return phase_map.get(phases[0], phases[0])

    @staticmethod
    def _map_status(status: Optional[str]) -> Optional[str]:
        if not status:
            return None
        status_map = {
            "RECRUITING": "recruiting",
            "ACTIVE_NOT_RECRUITING": "active",
            "COMPLETED": "completed",
            "TERMINATED": "terminated",
            "SUSPENDED": "terminated",
            "WITHDRAWN": "terminated",
            "NOT_YET_RECRUITING": "recruiting",
        }
        return status_map.get(status, status.lower())

    @staticmethod
    def _parse_date(date_str: Optional[str]) -> Optional[datetime]:
        if not date_str:
            return None
        if isinstance(date_str, datetime):
            return date_str
        for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
            try:
                return datetime.strptime(date_str, fmt)
            except ValueError:
                continue
        return None


ctgov_crawler = CTGovCrawler()
