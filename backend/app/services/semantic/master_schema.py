"""Master Schema Builder - builds unified master schema organized by semantic domains."""

from datetime import datetime
from typing import Dict, List
from app.core.logging import get_logger
from app.models.job import Job
from app.models.semantic import Domain, MasterSchema
from app.services.ingestion.manager import IngestionManager
from app.services.semantic.domain_detector import SemanticDomainDetector

logger = get_logger(__name__)


class MasterSchemaBuilder:
    """
    Builds unified master schema from discovered domains.
    Creates domain-based schema that all columns map to.
    """

    def __init__(self, domain_detector: SemanticDomainDetector = None):
        self.domain_detector = domain_detector or SemanticDomainDetector()

    def build_master_schema(
        self,
        jobs: List[Job],
        ingestion_manager: IngestionManager
    ) -> MasterSchema:
        """
        Build master schema from all jobs.

        Returns:
            MasterSchema with:
            - Domain definitions
            - Column mappings to domains
            - Normalization rules
        """
        logger.info('Building master schema', job_count=len(jobs))

        # 1. Discover domains
        domains = self.domain_detector.discover_domains(jobs, ingestion_manager)

        if not domains:
            logger.warning('No domains discovered, returning empty schema')
            return MasterSchema(
                domains={},
                column_mappings={},
                created_at=datetime.utcnow()
            )

        # 2. Create domain definitions
        domain_definitions = {}
        for domain_name, domain in domains.items():
            domain_definitions[domain_name] = {
                "semantic_meaning": domain.semantic_meaning,
                "data_type": domain.data_type,
                "master_field": domain.master_field,
                "units": list(domain.units),
                "value_patterns": list(domain.value_patterns),
                "normalization_rules": self._generate_normalization_rules(domain),
                "column_count": len(domain.columns),
                "confidence": domain.confidence
            }

        logger.info('Domain definitions created', domain_count=len(domain_definitions))

        # 3. Create column mappings
        column_mappings = {}
        for domain_name, domain in domains.items():
            for job_id, field_name in domain.columns:
                column_mappings[(job_id, field_name)] = {
                    "domain": domain_name,
                    "master_field": domain.master_field,
                    "normalization": domain_definitions[domain_name]["normalization_rules"],
                    "semantic_meaning": domain.semantic_meaning,
                    "confidence": domain.confidence
                }

        logger.info('Column mappings created', mapping_count=len(column_mappings))

        # 4. Build master schema
        master_schema = MasterSchema(
            domains=domain_definitions,
            column_mappings=column_mappings,
            created_at=datetime.utcnow()
        )

        logger.info('Master schema built successfully', domain_count=len(domain_definitions), mapping_count=len(column_mappings))
        return master_schema

    def _generate_normalization_rules(self, domain: Domain) -> Dict[str, any]:
        """Generate normalization rules for domain"""
        rules = {
            "target_unit": None,
            "target_format": "string",
            "conversion_required": False,
            "data_type": domain.data_type
        }

        # For monetary values, set target unit
        if domain.semantic_meaning == "monetary_value":
            # Prefer USD if available, otherwise use first unit found
            if "USD" in domain.units or "$" in domain.units:
                rules["target_unit"] = "USD"
            elif domain.units:
                rules["target_unit"] = list(domain.units)[0]
            rules["target_format"] = "numeric"
            rules["conversion_required"] = len(domain.units) > 1

        # For numeric domains
        elif domain.data_type in ["integer", "float", "continuous_float"]:
            rules["target_format"] = "numeric"

        # For date/time domains
        elif domain.semantic_meaning == "date_time":
            rules["target_format"] = "datetime"
            rules["target_unit"] = None

        # For quantity domains
        elif domain.semantic_meaning == "quantity":
            rules["target_format"] = "numeric"
            if domain.units:
                rules["target_unit"] = list(domain.units)[0]

        # For percentage domains
        elif domain.semantic_meaning == "percentage":
            rules["target_format"] = "numeric"
            rules["target_unit"] = "percent"

        return rules

    def update_master_schema(
        self,
        existing_schema: MasterSchema,
        new_jobs: List[Job],
        ingestion_manager: IngestionManager
    ) -> MasterSchema:
        """
        Update existing master schema with new jobs.

        This allows incremental schema building as new files are added.
        """
        logger.info('Updating master schema', existing_domains=len(existing_schema.domains), new_jobs=len(new_jobs))

        # Discover domains for new jobs
        new_domains = self.domain_detector.discover_domains(new_jobs, ingestion_manager)

        # Merge with existing domains
        updated_domains = dict(existing_schema.domains)
        updated_mappings = dict(existing_schema.column_mappings)

        for domain_name, domain in new_domains.items():
            if domain_name in updated_domains:
                # Merge into existing domain
                existing_domain = updated_domains[domain_name]
                # Add new columns
                for job_id, field_name in domain.columns:
                    if (job_id, field_name) not in updated_mappings:
                        updated_mappings[(job_id, field_name)] = {
                            "domain": domain_name,
                            "master_field": domain.master_field,
                            "normalization": self._generate_normalization_rules(domain),
                            "semantic_meaning": domain.semantic_meaning,
                            "confidence": domain.confidence
                        }
                # Update units and patterns
                existing_units = set(existing_domain.get("units", []))
                existing_units.update(domain.units)
                existing_domain["units"] = list(existing_units)

                existing_patterns = set(existing_domain.get("value_patterns", []))
                existing_patterns.update(domain.value_patterns)
                existing_domain["value_patterns"] = list(existing_patterns)

                existing_domain["column_count"] = len([k for k in updated_mappings.keys() if updated_mappings[k]["domain"] == domain_name])
            else:
                # New domain
                updated_domains[domain_name] = {
                    "semantic_meaning": domain.semantic_meaning,
                    "data_type": domain.data_type,
                    "master_field": domain.master_field,
                    "units": list(domain.units),
                    "value_patterns": list(domain.value_patterns),
                    "normalization_rules": self._generate_normalization_rules(domain),
                    "column_count": len(domain.columns),
                    "confidence": domain.confidence
                }
                # Add mappings
                for job_id, field_name in domain.columns:
                    updated_mappings[(job_id, field_name)] = {
                        "domain": domain_name,
                        "master_field": domain.master_field,
                        "normalization": updated_domains[domain_name]["normalization_rules"],
                        "semantic_meaning": domain.semantic_meaning,
                        "confidence": domain.confidence
                    }

        return MasterSchema(
            domains=updated_domains,
            column_mappings=updated_mappings,
            created_at=existing_schema.created_at,
            version=existing_schema.version
        )

