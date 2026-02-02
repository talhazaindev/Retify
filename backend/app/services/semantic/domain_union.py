"""Domain Union Engine - creates unified views by semantic domain across multiple files."""

from typing import Dict, List
import pandas as pd
from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.job import Job
from app.models.semantic import MasterSchema
from app.services.ingestion.manager import IngestionManager
from app.services.semantic.unit_normalizer import UnitNormalizer

settings = get_settings()
logger = get_logger(__name__)


class DomainUnionEngine:
    """
    Creates unified views by semantic domain.
    Merges columns from multiple files into domain groups.
    """

    def __init__(
        self,
        master_schema: MasterSchema,
        unit_normalizer: UnitNormalizer = None
    ):
        self.master_schema = master_schema
        self.unit_normalizer = unit_normalizer or UnitNormalizer()

    def create_unified_domain_view(
        self,
        domain_name: str,
        jobs: List[Job],
        ingestion_manager: IngestionManager
    ) -> pd.DataFrame:
        """
        Create unified view for a specific domain.

        Example: All price columns from all files → single "price" column
        """
        logger.info('Creating unified domain view', domain_name=domain_name, job_count=len(jobs))

        # 1. Get all columns in this domain
        domain_columns = []
        for (job_id, field_name), mapping in self.master_schema.column_mappings.items():
            if mapping["domain"] == domain_name:
                domain_columns.append((job_id, field_name, mapping))

        if not domain_columns:
            logger.warning('No columns found for domain', domain_name=domain_name)
            return pd.DataFrame()

        logger.info('Found columns for domain', domain_name=domain_name, column_count=len(domain_columns))

        # 2. Load data from all relevant jobs
        job_data = {}
        for job_id, _, _ in domain_columns:
            if job_id not in job_data:
                job = next((j for j in jobs if j.id == job_id), None)
                if not job:
                    logger.warning('Job not found', job_id=job_id)
                    continue

                try:
                    file_path = settings.UPLOAD_DIR / job.filename
                    if not file_path.exists():
                        logger.warning('File not found', job_id=job_id, filename=job.filename)
                        continue

                    result = ingestion_manager.ingest_file(file_path)
                    job_data[job_id] = result["data"]
                    logger.debug('File loaded for union', job_id=job_id, rows=len(result["data"]))
                except Exception as e:
                    logger.warning('Failed to load file for union', job_id=job_id, error=str(e))
                    continue

        if not job_data:
            logger.warning('No job data loaded for domain union', domain_name=domain_name)
            return pd.DataFrame()

        # 3. Extract and normalize columns
        unified_rows = []
        max_rows = 0

        for job_id, field_name, mapping in domain_columns:
            if job_id not in job_data:
                continue

            df = job_data[job_id]
            if field_name not in df.columns:
                logger.warning('Field not found in dataframe', job_id=job_id, field_name=field_name)
                continue

            # Get normalization rules
            normalization = mapping.get("normalization", {})
            target_unit = normalization.get("target_unit")
            target_format = normalization.get("target_format", "string")

            # Normalize values
            normalized_values = []
            for val in df[field_name]:
                if pd.isna(val):
                    normalized_values.append(None)
                    continue

                try:
                    if target_format == "numeric" and target_unit:
                        # Normalize monetary/quantity values
                        norm_val, norm_unit = self.unit_normalizer.normalize_value(
                            str(val),
                            target_unit=target_unit
                        )
                        normalized_values.append(norm_val)
                    elif target_format == "datetime":
                        # Normalize datetime values
                        try:
                            norm_val = pd.to_datetime(val)
                            normalized_values.append(norm_val)
                        except:
                            normalized_values.append(None)
                    else:
                        # Keep as string
                        normalized_values.append(str(val))
                except Exception as e:
                    logger.debug('Normalization failed', value=val, error=str(e))
                    normalized_values.append(None)

            # Track max rows
            max_rows = max(max_rows, len(normalized_values))

            # Add to unified rows
            master_field = mapping.get("master_field", field_name)
            for idx, norm_val in enumerate(normalized_values):
                if idx >= len(unified_rows):
                    unified_rows.append({})
                # Use temporary column name with job_id to avoid conflicts
                unified_rows[idx][f"{master_field}_{job_id}"] = norm_val

        if not unified_rows:
            logger.warning('No unified rows created', domain_name=domain_name)
            return pd.DataFrame()

        # 4. Create unified DataFrame
        unified_df = pd.DataFrame(unified_rows)

        # 5. Merge columns with same master field (if multiple files have same domain)
        # This creates the true "union" - all price columns become one
        domain_info = self.master_schema.domains.get(domain_name, {})
        master_field = domain_info.get("master_field", domain_name.replace("_domain", ""))

        # Find all columns that map to the same master field
        master_field_columns = [
            col for col in unified_df.columns
            if col.startswith(f"{master_field}_")
        ]

        if len(master_field_columns) > 1:
            logger.info('Merging columns with same master field', master_field=master_field, column_count=len(master_field_columns))

            # Merge strategy: take first non-null value, or average for numeric
            if domain_info.get("data_type") in ["float", "integer", "continuous_float"]:
                # For numeric: average non-null values
                unified_df[master_field] = unified_df[master_field_columns].apply(
                    lambda row: row.dropna().mean() if not row.dropna().empty else None,
                    axis=1
                )
            else:
                # For non-numeric: take first non-null value
                unified_df[master_field] = unified_df[master_field_columns].apply(
                    lambda row: row.dropna().iloc[0] if not row.dropna().empty else None,
                    axis=1
                )

            # Drop individual columns
            unified_df = unified_df.drop(columns=master_field_columns)

        elif len(master_field_columns) == 1:
            # Rename single column to master field
            unified_df = unified_df.rename(columns={master_field_columns[0]: master_field})

        logger.info('Unified domain view created', domain_name=domain_name, rows=len(unified_df), columns=list(unified_df.columns))
        return unified_df

    def create_all_domain_views(
        self,
        jobs: List[Job],
        ingestion_manager: IngestionManager
    ) -> Dict[str, pd.DataFrame]:
        """Create unified views for all domains"""
        logger.info('Creating unified views for all domains', domain_count=len(self.master_schema.domains), job_count=len(jobs))

        views = {}
        for domain_name in self.master_schema.domains.keys():
            try:
                view = self.create_unified_domain_view(domain_name, jobs, ingestion_manager)
                if not view.empty:
                    views[domain_name] = view
                    logger.info('Domain view created', domain_name=domain_name, rows=len(view))
            except Exception as e:
                logger.error('Failed to create domain view', domain_name=domain_name, error=str(e), exc_info=True)
                continue

        logger.info('All domain views created', view_count=len(views))
        return views

    def merge_domain_views(
        self,
        domain_views: Dict[str, pd.DataFrame],
        join_key: str = None
    ) -> pd.DataFrame:
        """
        Merge multiple domain views into a single unified table.

        Args:
            domain_views: Dictionary of domain_name -> DataFrame
            join_key: Optional key to join on (e.g., row index)

        Returns:
            Merged DataFrame with all domains as columns
        """
        if not domain_views:
            return pd.DataFrame()

        logger.info('Merging domain views', domain_count=len(domain_views))

        # Start with first domain view
        merged_df = None
        for domain_name, df in domain_views.items():
            if merged_df is None:
                merged_df = df.copy()
                # Add domain prefix to column names to avoid conflicts
                merged_df.columns = [f"{domain_name}_{col}" for col in merged_df.columns]
            else:
                # Merge with existing dataframe
                if join_key and join_key in df.columns and join_key in merged_df.columns:
                    merged_df = merged_df.merge(
                        df,
                        on=join_key,
                        how='outer',
                        suffixes=('', f'_{domain_name}')
                    )
                else:
                    # Merge by index
                    merged_df = pd.concat([merged_df, df], axis=1)

        logger.info('Domain views merged', final_rows=len(merged_df), final_columns=len(merged_df.columns))
        return merged_df

