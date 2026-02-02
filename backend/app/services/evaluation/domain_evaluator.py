from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from collections import defaultdict
from sklearn.metrics import silhouette_score, davies_bouldin_score
from sklearn.metrics.pairwise import cosine_similarity
from app.core.logging import get_logger
from app.models.evaluation import DomainEvaluationResult, EvaluationGrade
from app.services.llm.embeddings import EmbeddingService
from app.services.processing.phase_5_validation_reporting.evaluation_coordinator import EvaluationCoordinator
from app.services.ingestion.manager import IngestionManager
from app.core.config import get_settings

logger = get_logger(__name__)
settings = get_settings()




class DomainEvaluator:
    
    def __init__(self):
        self.embedding_service = None
        self.evaluation_coordinator = EvaluationCoordinator()
        self.ingestion_manager = IngestionManager()
        self._initialize_embedding_service()
    
    def _initialize_embedding_service(self):
        try:
            self.embedding_service = EmbeddingService()
            self.embedding_service.preload_model()
            logger.info('Embedding service initialized for domain evaluation')
        except Exception as e:
            logger.warning('Embedding service not available for domain evaluation', error=str(e))
            self.embedding_service = None
    
    def evaluate_domain_discovery(
        self,
        master_schema: Dict[str, Any],
        job_data: Dict[int, Dict[str, Any]]
    ) -> DomainEvaluationResult:
        from datetime import datetime
        
        logger.info('Starting domain discovery evaluation',
                   domain_count=len(master_schema.get('domains', {})),
                   job_count=len(job_data))
        
        domains = master_schema.get('domains', {})
        column_mappings = master_schema.get('column_mappings', {})
        
        if not domains:
            return DomainEvaluationResult(
                embedding_coherence=0.0,
                silhouette_score=0.0,
                domain_coverage=0.0,
                stability_score=1.0,
                davies_bouldin_index=1.0,
                overall_score=0.0,
                evaluation_grade='D',
                domain_count=0,
                total_fields=0,
                fields_in_domains=0,
                evaluation_timestamp=datetime.utcnow().isoformat()
            )
        
        all_fields = set()
        for job_id, data in job_data.items():
            df = data.get('df')
            if df is not None:
                all_fields.update([(job_id, col) for col in df.columns])
        
        total_fields = len(all_fields)
        fields_in_domains = len(column_mappings)
        
        embedding_coherence = self.calculate_embedding_coherence(domains, job_data)
        silhouette = self.calculate_silhouette_score(domains, job_data)
        domain_coverage = fields_in_domains / total_fields if total_fields > 0 else 0.0
        davies_bouldin = self.calculate_davies_bouldin_index(domains, job_data)
        
        overall_score = self._calculate_overall_score(
            embedding_coherence,
            silhouette,
            domain_coverage,
            davies_bouldin
        )
        
        evaluation_grade = EvaluationGrade.calculate_grade(overall_score)
        
        result = DomainEvaluationResult(
            embedding_coherence=embedding_coherence,
            silhouette_score=silhouette,
            domain_coverage=domain_coverage,
            stability_score=1.0,
            davies_bouldin_index=davies_bouldin,
            overall_score=overall_score,
            evaluation_grade=evaluation_grade,
            domain_count=len(domains),
            total_fields=total_fields,
            fields_in_domains=fields_in_domains,
            evaluation_timestamp=datetime.utcnow().isoformat()
        )
        
        logger.info('Domain evaluation completed',
                   overall_score=result.overall_score,
                   grade=result.evaluation_grade,
                   domain_count=result.domain_count)
        
        return result
    
    def calculate_embedding_coherence(
        self,
        domains: Dict[str, Dict[str, Any]],
        job_data: Dict[int, Dict[str, Any]]
    ) -> float:
        if not self.embedding_service or not domains:
            return 0.5
        
        try:
            all_embeddings = []
            cluster_labels = []
            field_to_index = {}
            index = 0
            
            for domain_name, domain_info in domains.items():
                columns = domain_info.get('columns', [])
                if isinstance(columns, list) and columns:
                    for col_info in columns:
                        if isinstance(col_info, tuple) and len(col_info) == 2:
                            job_id, field_name = col_info
                        elif isinstance(col_info, dict):
                            job_id = col_info.get('job_id')
                            field_name = col_info.get('field_name')
                        else:
                            continue
                        
                        if job_id not in job_data:
                            continue
                        
                        df = job_data[job_id].get('df')
                        if df is None or field_name not in df.columns:
                            continue
                        
                        try:
                            sample_values = df[field_name].dropna().head(5).astype(str).tolist()
                            field_text = f"{field_name} {' '.join(sample_values)}"
                            embedding = self.embedding_service.generate_embedding(field_text)
                            all_embeddings.append(embedding)
                            cluster_labels.append(index)
                            field_to_index[(job_id, field_name)] = len(all_embeddings) - 1
                        except Exception as e:
                            logger.debug('Failed to generate embedding for field', 
                                       job_id=job_id, field=field_name, error=str(e))
                            continue
                
                index += 1
            
            if len(all_embeddings) < 2 or len(set(cluster_labels)) < 2:
                return 0.5
            
            coherence = self.evaluation_coordinator.calculate_embedding_coherence(
                all_embeddings,
                cluster_labels
            )
            
            return float(coherence)
            
        except Exception as e:
            logger.warning('Embedding coherence calculation failed', error=str(e))
            return 0.5
    
    def calculate_silhouette_score(
        self,
        domains: Dict[str, Dict[str, Any]],
        job_data: Dict[int, Dict[str, Any]]
    ) -> float:
        if not self.embedding_service or not domains:
            return 0.0
        
        try:
            all_embeddings = []
            cluster_labels = []
            
            for domain_idx, (domain_name, domain_info) in enumerate(domains.items()):
                columns = domain_info.get('columns', [])
                if isinstance(columns, list) and columns:
                    for col_info in columns:
                        if isinstance(col_info, tuple) and len(col_info) == 2:
                            job_id, field_name = col_info
                        elif isinstance(col_info, dict):
                            job_id = col_info.get('job_id')
                            field_name = col_info.get('field_name')
                        else:
                            continue
                        
                        if job_id not in job_data:
                            continue
                        
                        df = job_data[job_id].get('df')
                        if df is None or field_name not in df.columns:
                            continue
                        
                        try:
                            sample_values = df[field_name].dropna().head(5).astype(str).tolist()
                            field_text = f"{field_name} {' '.join(sample_values)}"
                            embedding = self.embedding_service.generate_embedding(field_text)
                            all_embeddings.append(embedding)
                            cluster_labels.append(domain_idx)
                        except Exception:
                            continue
            
            if len(all_embeddings) < 2 or len(set(cluster_labels)) < 2:
                return 0.0
            
            embeddings_array = np.array(all_embeddings)
            silhouette = silhouette_score(embeddings_array, cluster_labels, metric='cosine')
            
            return float(max(0.0, min(1.0, (silhouette + 1) / 2)))
            
        except Exception as e:
            logger.warning('Silhouette score calculation failed', error=str(e))
            return 0.0
    
    def calculate_domain_coverage(
        self,
        master_schema: Dict[str, Any],
        job_data: Dict[int, Dict[str, Any]]
    ) -> float:
        domains = master_schema.get('domains', {})
        column_mappings = master_schema.get('column_mappings', {})
        
        all_fields = set()
        for job_id, data in job_data.items():
            df = data.get('df')
            if df is not None:
                all_fields.update([(job_id, col) for col in df.columns])
        
        total_fields = len(all_fields)
        if total_fields == 0:
            return 0.0
        
        mapped_fields = len(column_mappings)
        coverage = mapped_fields / total_fields
        
        return float(coverage)
    
    def calculate_davies_bouldin_index(
        self,
        domains: Dict[str, Dict[str, Any]],
        job_data: Dict[int, Dict[str, Any]]
    ) -> float:
        if not self.embedding_service or not domains:
            return 1.0
        
        try:
            all_embeddings = []
            cluster_labels = []
            
            for domain_idx, (domain_name, domain_info) in enumerate(domains.items()):
                columns = domain_info.get('columns', [])
                if isinstance(columns, list) and columns:
                    for col_info in columns:
                        if isinstance(col_info, tuple) and len(col_info) == 2:
                            job_id, field_name = col_info
                        elif isinstance(col_info, dict):
                            job_id = col_info.get('job_id')
                            field_name = col_info.get('field_name')
                        else:
                            continue
                        
                        if job_id not in job_data:
                            continue
                        
                        df = job_data[job_id].get('df')
                        if df is None or field_name not in df.columns:
                            continue
                        
                        try:
                            sample_values = df[field_name].dropna().head(5).astype(str).tolist()
                            field_text = f"{field_name} {' '.join(sample_values)}"
                            embedding = self.embedding_service.generate_embedding(field_text)
                            all_embeddings.append(embedding)
                            cluster_labels.append(domain_idx)
                        except Exception:
                            continue
            
            if len(all_embeddings) < 2 or len(set(cluster_labels)) < 2:
                return 1.0
            
            embeddings_array = np.array(all_embeddings)
            db_index = davies_bouldin_score(embeddings_array, cluster_labels)
            
            normalized_db = 1.0 / (1.0 + db_index)
            
            return float(max(0.0, min(1.0, normalized_db)))
            
        except Exception as e:
            logger.warning('Davies-Bouldin index calculation failed', error=str(e))
            return 1.0
    
    def calculate_domain_stability(
        self,
        job_ids: List[int]
    ) -> float:
        from app.database.connection import get_session
        from app.models.job import Job
        
        session_gen = get_session()
        session = next(session_gen)
        
        try:
            master_schemas = []
            for job_id in job_ids:
                job = session.get(Job, job_id)
                if not job or not job.job_metadata:
                    continue
                
                master_schema = job.job_metadata.get('master_schema')
                if master_schema:
                    master_schemas.append(master_schema)
            
            if len(master_schemas) < 2:
                return 1.0
            
            def evaluate_domain_consistency(schemas: List[Dict[str, Any]]) -> float:
                if not schemas:
                    return 0.0
                
                domain_sets = []
                for schema in schemas:
                    domains = schema.get('domains', {})
                    domain_names = set(domains.keys())
                    domain_sets.append(domain_names)
                
                if not domain_sets:
                    return 0.0
                
                base_set = domain_sets[0]
                similarities = []
                
                for other_set in domain_sets[1:]:
                    if not base_set and not other_set:
                        similarities.append(1.0)
                    elif not base_set or not other_set:
                        similarities.append(0.0)
                    else:
                        intersection = len(base_set & other_set)
                        union = len(base_set | other_set)
                        jaccard = intersection / union if union > 0 else 0.0
                        similarities.append(jaccard)
                
                return np.mean(similarities) if similarities else 0.0
            
            stability = self.evaluation_coordinator.calculate_bootstrap_stability(
                master_schemas,
                evaluate_domain_consistency
            )
            
            return float(stability)
            
        except Exception as e:
            logger.warning('Domain stability calculation failed', error=str(e))
            return 0.5
        finally:
            try:
                session.close()
            except Exception:
                pass
    
    def _calculate_overall_score(
        self,
        embedding_coherence: float,
        silhouette_score: float,
        domain_coverage: float,
        davies_bouldin: float
    ) -> float:
        coherence_weight = 0.30
        silhouette_weight = 0.25
        coverage_weight = 0.25
        db_weight = 0.20
        
        overall = (
            embedding_coherence * coherence_weight +
            silhouette_score * silhouette_weight +
            domain_coverage * coverage_weight +
            davies_bouldin * db_weight
        )
        
        return float(max(0.0, min(1.0, overall)))

