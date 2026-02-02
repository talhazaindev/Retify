"""Semantic Domain Detector - discovers semantic domains by analyzing columns across all files."""

from pathlib import Path
from typing import Dict, List
from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.job import Job
from app.models.semantic import Domain
from app.services.ingestion.manager import IngestionManager
from app.services.semantic.value_analyzer import ValueSemanticAnalyzer

settings = get_settings()
logger = get_logger(__name__)


class SemanticDomainDetector:
    """
    Discovers semantic domains across multiple files.
    Groups columns that represent the same concept regardless of naming.
    """

    def __init__(self, value_analyzer: ValueSemanticAnalyzer = None, llm_client=None):
        self.value_analyzer = value_analyzer or ValueSemanticAnalyzer(llm_client=llm_client)
        self.llm_client = llm_client

    def discover_domains(
        self,
        jobs: List[Job],
        ingestion_manager: IngestionManager
    ) -> Dict[str, Domain]:
        """
        Discover semantic domains across all files.

        Returns:
            {
                "price_domain": Domain(...),
                "product_domain": Domain(...),
                ...
            }
        """
        logger.info('Starting domain discovery', job_count=len(jobs))

        # 1. Load data from all jobs
        job_data = {}
        for job in jobs:
            try:
                file_path = settings.UPLOAD_DIR / job.filename
                if not file_path.exists():
                    logger.warning('File not found for domain discovery', job_id=job.id, filename=job.filename)
                    continue

                result = ingestion_manager.ingest_file(file_path)
                job_data[job.id] = {
                    "df": result["data"],
                    "job": job
                }
                logger.debug('File loaded for domain discovery', job_id=job.id, rows=len(result["data"]), columns=list(result["data"].columns))
            except Exception as e:
                logger.warning('Failed to load file for domain discovery', job_id=job.id, filename=job.filename, error=str(e))
                continue

        if not job_data:
            logger.warning('No job data loaded for domain discovery')
            return {}

        # 2. Analyze each column semantically
        column_analyses = {}
        for job_id, data in job_data.items():
            df = data["df"]
            for col_name in df.columns:
                try:
                    sample_values = df[col_name].dropna().head(50).tolist()
                    if not sample_values:
                        logger.debug('Column has no non-null values, using fallback analysis', 
                                   job_id=job_id, column=col_name)
                        fallback_analysis = {
                            "semantic_category": "text",
                            "detected_unit": None,
                            "value_patterns": [],
                            "normalized_values": [],
                            "confidence": 0.5,
                            "data_type": str(df[col_name].dtype)
                        }
                        column_analyses[(job_id, col_name)] = fallback_analysis
                        continue

                    analysis = self.value_analyzer.analyze_column_semantics(
                        col_name, sample_values, str(df[col_name].dtype)
                    )
                    column_analyses[(job_id, col_name)] = analysis
                    logger.debug(
                        'Column analyzed',
                        job_id=job_id,
                        column=col_name,
                        category=analysis["semantic_category"],
                        unit=analysis.get("detected_unit")
                    )
                except Exception as e:
                    logger.warning('Failed to analyze column, using fallback', 
                                 job_id=job_id, column=col_name, error=str(e))
                    try:
                        df = data["df"]
                        fallback_analysis = {
                            "semantic_category": "text",
                            "detected_unit": None,
                            "value_patterns": [],
                            "normalized_values": [],
                            "confidence": 0.3,
                            "data_type": str(df[col_name].dtype) if col_name in df.columns else "auto"
                        }
                        column_analyses[(job_id, col_name)] = fallback_analysis
                    except Exception:
                        pass
                    continue

        logger.info('Column analysis completed', total_columns=len(column_analyses))

        if not column_analyses:
            logger.warning('No columns analyzed, creating fallback domains from raw columns')
            domains = {}
            for job_id, data in job_data.items():
                df = data["df"]
                for col_name in df.columns:
                    try:
                        fallback_category = "text"
                        domain_key = self._get_domain_key(fallback_category, {})
                        
                        if domain_key not in domains:
                            domains[domain_key] = Domain(
                                name=domain_key,
                                semantic_meaning=fallback_category,
                                columns=[],
                                data_type=str(df[col_name].dtype),
                                units=set(),
                                value_patterns=set(),
                                master_field="",
                                confidence=0.5
                            )
                        
                        domains[domain_key].columns.append((job_id, col_name))
                    except Exception as e:
                        logger.warning('Failed to create fallback domain for column', 
                                     job_id=job_id, column=col_name, error=str(e))
                        continue
            
            if domains:
                for domain in domains.values():
                    domain.master_field = self._assign_master_field(domain)
                logger.info('Fallback domain discovery completed', total_domains=len(domains))
                return domains

        # 3. Group columns by semantic category
        domains = {}
        for (job_id, col_name), analysis in column_analyses.items():
            category = analysis["semantic_category"]
            domain_key = self._get_domain_key(category, analysis)

            if domain_key not in domains:
                domains[domain_key] = Domain(
                    name=domain_key,
                    semantic_meaning=category,
                    columns=[],
                    data_type=analysis.get("data_type", "auto"),
                    units=set(),
                    value_patterns=set(),
                    master_field="",
                    confidence=analysis.get("confidence", 0.7)
                )

            domains[domain_key].columns.append((job_id, col_name))
            if analysis.get("detected_unit"):
                domains[domain_key].units.add(analysis["detected_unit"])
            domains[domain_key].value_patterns.update(analysis.get("value_patterns", []))

        logger.info('Domains grouped', domain_count=len(domains), domains=list(domains.keys()))

        # 4. Enhance with LLM (if available)
        if self.llm_client:
            try:
                domains = self._enhance_domains_with_llm(domains, column_analyses)
                logger.info('LLM enhancement completed')
            except Exception as e:
                logger.warning('LLM enhancement failed, using original domains', error=str(e))

        # 5. Assign master field names
        for domain in domains.values():
            domain.master_field = self._assign_master_field(domain)

        logger.info('Domain discovery completed', total_domains=len(domains))
        return domains

    def _get_domain_key(self, category: str, analysis: Dict) -> str:
        """Generate domain key from category and analysis"""
        # Map semantic categories to domain keys
        category_map = {
            "monetary_value": "price_domain",
            "identifier": "identifier_domain",
            "product": "product_domain",
            "location": "location_domain",
            "date_time": "date_domain",
            "quantity": "quantity_domain",
            "percentage": "percentage_domain",
            "boolean": "boolean_domain",
            "text": "text_domain",
        }
        return category_map.get(category, f"{category}_domain")

    def _assign_master_field(self, domain: Domain) -> str:
        """Assign canonical master field name for domain"""
        # Use most common field name, or semantic name
        if domain.columns:
            # Count field name occurrences
            field_names = [col[1] for col in domain.columns]
            most_common = max(set(field_names), key=field_names.count)

            # Map to canonical name based on domain
            canonical_map = {
                "price_domain": "price",
                "product_domain": "product_name",
                "location_domain": "location",
                "identifier_domain": "id",
                "date_domain": "date",
                "quantity_domain": "quantity",
                "percentage_domain": "percentage",
                "boolean_domain": "is_active",
                "text_domain": "text",
            }

            # If domain has a canonical mapping, use it
            if domain.name in canonical_map:
                return canonical_map[domain.name]

            # Otherwise, use most common field name (normalized)
            return most_common.lower().replace(' ', '_').replace('-', '_')

        return domain.name.replace("_domain", "")

    def _enhance_domains_with_llm(
        self,
        domains: Dict[str, Domain],
        column_analyses: Dict
    ) -> Dict[str, Domain]:
        """Enhance domain discovery with LLM analysis"""
        if not self.llm_client:
            return domains

        try:
            # For each domain, ask LLM to validate and refine
            enhanced_domains = {}
            for domain_name, domain in domains.items():
                # Prepare context for LLM
                sample_columns = domain.columns[:5]  # Sample first 5 columns
                column_info = []
                for job_id, col_name in sample_columns:
                    analysis = column_analyses.get((job_id, col_name), {})
                    column_info.append({
                        "name": col_name,
                        "category": analysis.get("semantic_category", ""),
                        "unit": analysis.get("detected_unit", ""),
                        "patterns": analysis.get("value_patterns", [])
                    })

                prompt = f"""Analyze this semantic domain:

Domain Name: {domain_name}
Semantic Meaning: {domain.semantic_meaning}
Data Type: {domain.data_type}
Units: {list(domain.units)}
Value Patterns: {list(domain.value_patterns)[:5]}

Sample Columns:
{column_info}

Is this domain correctly identified? Should any columns be moved to different domains?
Suggest a better master field name if needed.

Respond in JSON:
{{
    "domain_name": "...",
    "semantic_meaning": "...",
    "master_field": "...",
    "confidence": 0.0-1.0,
    "suggestions": "..."
}}"""

                response = self.llm_client.generate(prompt, temperature=0.2)
                from app.services.llm.json_parser import parse_llm_json_response
                llm_result = parse_llm_json_response(response, expected_keys=["domain_name"])

                if llm_result:
                    # Update domain with LLM suggestions
                    if llm_result.get("master_field"):
                        domain.master_field = llm_result["master_field"]
                    if llm_result.get("confidence"):
                        domain.confidence = float(llm_result["confidence"])

                enhanced_domains[domain_name] = domain

            return enhanced_domains
        except Exception as e:
            logger.warning('LLM domain enhancement failed', error=str(e))
            return domains

