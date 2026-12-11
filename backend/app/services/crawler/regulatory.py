import logging
from typing import Optional
from datetime import datetime

import httpx

logger = logging.getLogger(__name__)


class RegulatoryCrawler:
    """监管机构信息查询爬虫（FDA / EMA / CDE / PMDA）"""

    def __init__(self, timeout: float = 30.0):
        self.timeout = timeout
        self.fda_base = "https://api.fda.gov/drug"
        self.ema_base = "https://www.ema.europa.eu"
        self.cde_base = "https://www.cde.org.cn/main/xxgk/listpage"
        self.pmda_base = "https://www.pmda.go.jp"

    def _client(self) -> httpx.Client:
        return httpx.Client(timeout=self.timeout)

    # ------------------------------------------------------------------
    # FDA
    # ------------------------------------------------------------------

    def search_fda_approvals(
        self,
        drug_name: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> list[dict]:
        """搜索 FDA 药物批准信息"""
        # 使用 FDA NDC API 查询
        query_parts = []
        if drug_name:
            query_parts.append(f"generic_name:{drug_name}")
        if date_from:
            query_parts.append(f"approval_date:>={date_from}")
        if date_to:
            query_parts.append(f"approval_date:<={date_to}")

        if not query_parts:
            return []

        query = " AND ".join(query_parts)
        params = {
            "search": f"({query})",
            "limit": 100,
        }

        try:
            with self._client() as client:
                resp = client.get(
                    f"{self.fda_base}/ndc.json", params=params
                )
                resp.raise_for_status()
                data = resp.json()
        except Exception as e:
            logger.error(f"FDA search failed for drug={drug_name}: {e}")
            return []

        results = data.get("results", [])
        approvals = []
        for item in results:
            approvals.append({
                "drug_name": item.get("generic_name"),
                "brand_name": item.get("brand_name"),
                "manufacturer": item.get("labeler_name"),
                "approval_date": item.get("approval_date"),
                "ndc_code": item.get("product_ndc"),
                "dosage_form": item.get("dosage_form"),
                "route": item.get("route"),
                "active_ingredients": item.get("active_ingredients", []),
                "pharm_class": item.get("pharm_class"),
                "region": "us",
            })
        return approvals

    # ------------------------------------------------------------------
    # EMA
    # ------------------------------------------------------------------

    def search_ema_approvals(
        self,
        drug_name: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> list[dict]:
        """搜索 EMA 药物批准信息"""
        # EMA 没有公开的 REST API，使用网页搜索 + 解析
        results = []
        try:
            with self._client() as client:
                # 尝试 EMA EPAR 搜索页面
                params = {"q": drug_name or ""}
                resp = client.get(
                    f"{self.ema_base}/en/medicines/search",
                    params=params,
                )
                resp.raise_for_status()
                # EMA 页面为 HTML，返回基本结构
                html = resp.text
                results = self._parse_ema_page(html, drug_name)
        except Exception as e:
            logger.error(f"EMA search failed for drug={drug_name}: {e}")

        # 过滤日期
        if date_from or date_to:
            results = [
                r for r in results
                if self._date_in_range(r.get("approval_date"), date_from, date_to)
            ]

        return results

    def _parse_ema_page(self, html: str, drug_name: Optional[str]) -> list[dict]:
        """从 EMA 页面解析药物批准信息（简化实现）"""
        # EMA HTML 结构复杂，实际生产环境需使用 BeautifulSoup
        # 这里返回空列表，提示需要完整解析器
        logger.info("EMA HTML parsing requires BeautifulSoup for full implementation")
        return []

    # ------------------------------------------------------------------
    # CDE（中国国家药监局药品审评中心）
    # ------------------------------------------------------------------

    def search_cde_acceptances(
        self,
        drug_name: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> list[dict]:
        """搜索 CDE 受理/审评信息"""
        results = []
        try:
            with self._client() as client:
                # CDE 信息公开页面
                params = {}
                if drug_name:
                    params["searchName"] = drug_name

                resp = client.get(self.cde_base, params=params, timeout=self.timeout)
                resp.raise_for_status()

                # CDE 页面为动态加载，需要解析返回的 HTML
                html = resp.text
                results = self._parse_cde_page(html, drug_name)
        except Exception as e:
            logger.error(f"CDE search failed for drug={drug_name}: {e}")

        # 过滤日期
        if date_from or date_to:
            results = [
                r for r in results
                if self._date_in_range(r.get("acceptance_date"), date_from, date_to)
            ]

        return results

    def _parse_cde_page(self, html: str, drug_name: Optional[str]) -> list[dict]:
        """从 CDE 页面解析受理信息（简化实现）"""
        # CDE 使用动态渲染，实际生产需 Selenium 或逆向 API
        logger.info("CDE HTML parsing requires dynamic rendering support")
        return []

    # ------------------------------------------------------------------
    # PMDA（日本独立行政法人医药品医疗器械综合机构）
    # ------------------------------------------------------------------

    def search_pmda_approvals(
        self,
        drug_name: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> list[dict]:
        """搜索 PMDA 药物批准信息"""
        results = []
        try:
            with self._client() as client:
                # PMDA 药品搜索结果
                params = {"keyword": drug_name or ""}
                resp = client.get(
                    f"{self.pmda_base}/gojp/service/pflist/000.html",
                    params=params,
                    timeout=self.timeout,
                )
                resp.raise_for_status()
                html = resp.text
                results = self._parse_pmda_page(html, drug_name)
        except Exception as e:
            logger.error(f"PMDA search failed for drug={drug_name}: {e}")

        # 过滤日期
        if date_from or date_to:
            results = [
                r for r in results
                if self._date_in_range(r.get("approval_date"), date_from, date_to)
            ]

        return results

    def _parse_pmda_page(self, html: str, drug_name: Optional[str]) -> list[dict]:
        """从 PMDA 页面解析批准信息（简化实现）"""
        logger.info("PMDA HTML parsing requires BeautifulSoup for full implementation")
        return []

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _date_in_range(
        date_str: Optional[str],
        date_from: Optional[str],
        date_to: Optional[str],
    ) -> bool:
        """检查日期是否在指定范围内"""
        if not date_str:
            return False
        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            try:
                dt = datetime.strptime(date_str, "%Y-%m")
            except ValueError:
                return False

        if date_from:
            try:
                from_dt = datetime.strptime(date_from, "%Y-%m-%d")
                if dt < from_dt:
                    return False
            except ValueError:
                pass
        if date_to:
            try:
                to_dt = datetime.strptime(date_to, "%Y-%m-%d")
                if dt > to_dt:
                    return False
            except ValueError:
                pass
        return True


regulatory_crawler = RegulatoryCrawler()
