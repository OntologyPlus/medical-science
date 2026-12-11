import logging
from typing import Optional
from datetime import datetime

import httpx

logger = logging.getLogger(__name__)

API_BASE = "https://clinicaltrials.gov/api/v2/studies"


class ClinicalTrialsGovCrawler:
    """ClinicalTrials.gov API v2 爬虫"""

    def __init__(self, timeout: float = 30.0):
        self.timeout = timeout

    def _client(self) -> httpx.Client:
        return httpx.Client(timeout=self.timeout)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def search_trials(
        self,
        condition: str,
        intervention: Optional[str] = None,
        phase: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> list[dict]:
        """按条件/疾病搜索临床试验"""
        params: dict = {
            "query.cond": condition,
            "pageSize": min(limit, 1000),
            "format": "json",
        }
        if intervention:
            params["query.intr"] = intervention
        if phase:
            params["filter.overallStatus"] = status or ""
            params["filter.phase"] = phase
        if status:
            params["filter.overallStatus"] = status

        try:
            with self._client() as client:
                resp = client.get(API_BASE, params=params)
                resp.raise_for_status()
                data = resp.json()
        except Exception as e:
            logger.error(f"Failed to search trials for condition={condition}: {e}")
            return []

        studies = data.get("studies", [])
        return [self._normalize_study(s) for s in studies]

    def get_trial_detail(self, nct_id: str) -> Optional[dict]:
        """获取单个试验的完整详情"""
        params = {
            "query.ids": nct_id,
            "format": "json",
        }
        try:
            with self._client() as client:
                resp = client.get(API_BASE, params=params)
                resp.raise_for_status()
                data = resp.json()
        except Exception as e:
            logger.error(f"Failed to get trial detail for {nct_id}: {e}")
            return None

        studies = data.get("studies", [])
        if not studies:
            return None

        study = studies[0]
        return self._normalize_study(study)

    def get_trial_results(self, nct_id: str) -> Optional[dict]:
        """提取试验结果数据（疗效终点、SAE/TEAE 率）"""
        detail = self.get_trial_detail(nct_id)
        if not detail:
            return None

        results_section = detail.get("results_section", {})
        if not results_section:
            return None

        return self._extract_results(results_section)

    def download_protocol(
        self, nct_id: str, output_dir: str
    ) -> Optional[str]:
        """下载研究方案 PDF（如果可用）"""
        import os

        detail = self.get_trial_detail(nct_id)
        if not detail:
            return None

        # API v2 通常不直接提供 protocol PDF，
        # 但可以尝试从 references / links 中查找
        links = detail.get("links_section", [])
        protocol_url = None
        for link in links:
            url = link.get("href", "")
            if "protocol" in url.lower() or url.endswith(".pdf"):
                protocol_url = url
                break

        if not protocol_url:
            logger.info(f"No protocol PDF found for {nct_id}")
            return None

        try:
            os.makedirs(output_dir, exist_ok=True)
            file_path = os.path.join(output_dir, f"{nct_id}_protocol.pdf")
            with self._client() as client:
                resp = client.get(protocol_url)
                resp.raise_for_status()
                with open(file_path, "wb") as f:
                    f.write(resp.content)
            logger.info(f"Protocol downloaded: {file_path}")
            return file_path
        except Exception as e:
            logger.error(f"Failed to download protocol for {nct_id}: {e}")
            return None

    def parse_results_page(self, data: dict) -> dict:
        """将结果数据解析为标准格式"""
        return self._extract_results(data)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _normalize_study(self, study: dict) -> dict:
        """将 API 响应标准化为内部数据格式"""
        protocol = study.get("protocolSection", {})

        # 基本信息
        identification = protocol.get("identificationModule", {})
        conditions = protocol.get("conditionsModule", {})
        design = protocol.get("designModule", {})
        status_info = protocol.get("statusModule", {})
        eligibility = protocol.get("eligibilityModule", {})

        # 终点
        outcome = protocol.get("outcomesModule", {})

        # 结果（如果有）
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
                outcome.get("primaryOutcomes", []),
            ),
            "secondary_endpoints": self._extract_endpoints(
                outcome.get("secondaryOutcomes", []),
            ),
            "inclusion_criteria": eligibility.get("eligibilityCriteria"),
            "start_date": self._parse_date(
                status_info.get("startDateStruct", {}).get("date"),
            ),
            "completion_date": self._parse_date(
                status_info.get("completionDateStruct", {}).get("date"),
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
        result = []
        for intr in interventions:
            result.append({
                "type": intr.get("type"),
                "name": intr.get("name"),
                "description": intr.get("description"),
            })
        return result

    def _extract_endpoints(self, outcomes: list) -> list[dict]:
        endpoints = []
        for o in outcomes:
            endpoints.append({
                "measure": o.get("measure"),
                "description": o.get("description"),
                "time_frame": o.get("timeFrame"),
            })
        return endpoints

    def _extract_results(self, results_section: dict) -> dict:
        """从 resultsSection 中提取结构化结果"""
        outcomes = results_section.get("outcomesModule", {})
        adverse = results_section.get("adverseEventsModule", {})

        primary_outcomes = outcomes.get("primaryOutcomes", [])
        secondary_outcomes = outcomes.get("secondaryOutcomes", [])

        return {
            "primary_outcomes": [
                {
                    "measure": o.get("measure"),
                    "description": o.get("description"),
                    "time_frame": o.get("timeFrame"),
                    "results": o.get("results", []),
                }
                for o in primary_outcomes
            ],
            "secondary_outcomes": [
                {
                    "measure": o.get("measure"),
                    "description": o.get("description"),
                    "time_frame": o.get("timeFrame"),
                    "results": o.get("results", []),
                }
                for o in secondary_outcomes
            ],
            "adverse_events": {
                "serious_events": adverse.get("seriousEvents", []),
                "other_events": adverse.get("otherEvents", []),
                "event_counts": adverse.get("eventCounts", []),
            },
        }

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
        for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
            try:
                return datetime.strptime(date_str, fmt)
            except ValueError:
                continue
        return None


clinicaltrials_crawler = ClinicalTrialsGovCrawler()
