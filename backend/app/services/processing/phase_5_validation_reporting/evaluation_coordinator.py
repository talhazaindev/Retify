from typing import Dict, List, Any, Tuple
import numpy as np
import pandas as pd
from app.core.logging import get_logger
from app.database.connection import get_session
from app.models.job import Job

logger = get_logger(__name__)


class EvaluationCoordinator:

    def __init__(self):
        self.stability_samples = 10
        self.bootstrap_iterations = 5

    def calculate_stability_score(
        self,
        job_ids: List[int],
        evaluation_type: str
    ) -> float:
        if len(job_ids) < 2:
            return 1.0

        session_gen = get_session()
        session = next(session_gen)
        
        try:
            evaluations = []
            for job_id in job_ids:
                job = session.get(Job, job_id)
                if not job or not job.job_metadata:
                    continue
                
                if evaluation_type == 'domain':
                    eval_data = job.job_metadata.get('domain_evaluation', {})
                    score_key = 'overall_score'
                elif evaluation_type == 'schema':
                    eval_data = job.job_metadata.get('schema_evaluation', {})
                    score_key = 'overall_score'
                elif evaluation_type == 'entity':
                    eval_data = job.job_metadata.get('entity_evaluation', {})
                    score_key = 'overall_score'
                elif evaluation_type == 'relationship':
                    eval_data = job.job_metadata.get('relationship_evaluation', {})
                    score_key = 'overall_score'
                else:
                    continue
                
                if eval_data:
                    score = eval_data.get(score_key) or eval_data.get('overall_score', 0.0)
                    if score is not None and score >= 0:
                        evaluations.append(score)
            
            if len(evaluations) < 2:
                return 1.0
            
            mean_score = np.mean(evaluations)
            std_score = np.std(evaluations)
            
            if mean_score == 0:
                return 0.0
            
            stability = 1.0 - (std_score / mean_score) if mean_score > 0 else 0.0
            return max(0.0, min(1.0, stability))
        
        finally:
            session.close()

    def calculate_bootstrap_stability(
        self,
        data: List[Any],
        evaluation_func,
        iterations: int = None
    ) -> float:
        if not data or len(data) < 2:
            return 1.0
        
        iterations = iterations or self.bootstrap_iterations
        scores = []
        
        for _ in range(iterations):
            sample_size = max(2, int(len(data) * 0.8))
            sample_indices = np.random.choice(len(data), size=sample_size, replace=True)
            sample = [data[i] for i in sample_indices]
            
            try:
                score = evaluation_func(sample)
                if score is not None:
                    scores.append(score)
            except Exception:
                continue
        
        if len(scores) < 2:
            return 1.0
        
        mean_score = np.mean(scores)
        std_score = np.std(scores)
        
        if mean_score == 0:
            return 0.0
        
        stability = 1.0 - (std_score / mean_score) if mean_score > 0 else 0.0
        return max(0.0, min(1.0, stability))

    def calculate_embedding_coherence(
        self,
        embeddings: List[List[float]],
        cluster_labels: List[int]
    ) -> float:
        if not embeddings or len(embeddings) < 2:
            return 0.0
        
        embeddings_array = np.array(embeddings)
        unique_clusters = set(cluster_labels)
        
        if len(unique_clusters) < 2:
            return 0.0
        
        within_cluster_sims = []
        between_cluster_sims = []
        
        for cluster_id in unique_clusters:
            cluster_indices = [i for i, label in enumerate(cluster_labels) if label == cluster_id]
            
            if len(cluster_indices) < 2:
                continue
            
            for i in range(len(cluster_indices)):
                for j in range(i + 1, len(cluster_indices)):
                    idx1, idx2 = cluster_indices[i], cluster_indices[j]
                    sim = self._cosine_similarity(embeddings_array[idx1], embeddings_array[idx2])
                    within_cluster_sims.append(sim)
        
        cluster_list = list(unique_clusters)
        for i in range(len(cluster_list)):
            for j in range(i + 1, len(cluster_list)):
                cluster1_indices = [idx for idx, label in enumerate(cluster_labels) if label == cluster_list[i]]
                cluster2_indices = [idx for idx, label in enumerate(cluster_labels) if label == cluster_list[j]]
                
                if not cluster1_indices or not cluster2_indices:
                    continue
                
                for idx1 in cluster1_indices[:3]:
                    for idx2 in cluster2_indices[:3]:
                        sim = self._cosine_similarity(embeddings_array[idx1], embeddings_array[idx2])
                        between_cluster_sims.append(sim)
        
        if not within_cluster_sims:
            return 0.0
        
        avg_within = np.mean(within_cluster_sims)
        avg_between = np.mean(between_cluster_sims) if between_cluster_sims else 0.0
        
        if avg_between == 0.0:
            return min(1.0, avg_within)
        
        coherence = avg_within / (avg_within + avg_between) if (avg_within + avg_between) > 0 else 0.0
        return min(1.0, coherence)

    def calculate_composite_evaluation(
        self,
        job_ids: List[int]
    ) -> Dict[str, Any]:
        session_gen = get_session()
        session = next(session_gen)
        
        try:
            domain_scores = {}
            schema_scores = {}
            entity_scores = {}
            relationship_scores = {}
            
            for job_id in job_ids:
                job = session.get(Job, job_id)
                if not job or not job.job_metadata:
                    continue
                
                domain_eval = job.job_metadata.get('domain_evaluation', {})
                if domain_eval:
                    score = domain_eval.get('overall_score', 0.0)
                    if score is not None and score >= 0:
                        domain_scores[job_id] = score
                
                schema_eval = job.job_metadata.get('schema_evaluation', {})
                if schema_eval:
                    score = schema_eval.get('overall_score', 0.0)
                    if score is not None and score >= 0:
                        schema_scores[job_id] = score
                
                entity_eval = job.job_metadata.get('entity_evaluation', {})
                if entity_eval:
                    score = entity_eval.get('overall_score', 0.0)
                    if score is not None and score >= 0:
                        entity_scores[job_id] = score
                
                rel_eval = job.job_metadata.get('relationship_evaluation', {})
                if rel_eval:
                    score = rel_eval.get('overall_score', 0.0)
                    if score is not None and score >= 0:
                        relationship_scores[job_id] = score
            
            domain_avg = np.mean(list(domain_scores.values())) if domain_scores else 0.0
            schema_avg = np.mean(list(schema_scores.values())) if schema_scores else 0.0
            entity_avg = np.mean(list(entity_scores.values())) if entity_scores else 0.0
            relationship_avg = np.mean(list(relationship_scores.values())) if relationship_scores else 0.0
            
            domain_stability = self.calculate_stability_score(job_ids, 'domain')
            schema_stability = self.calculate_stability_score(job_ids, 'schema')
            entity_stability = self.calculate_stability_score(job_ids, 'entity')
            relationship_stability = self.calculate_stability_score(job_ids, 'relationship')
            
            composite_score = (
                domain_avg * 0.30 +
                schema_avg * 0.30 +
                entity_avg * 0.25 +
                relationship_avg * 0.15
            )
            
            stability_score = (
                domain_stability * 0.30 +
                schema_stability * 0.30 +
                entity_stability * 0.25 +
                relationship_stability * 0.15
            )
            
            overall_evaluation = (
                composite_score * 0.70 +
                stability_score * 0.30
            )
            
            return {
                'overall_evaluation_score': round(overall_evaluation, 3),
                'composite_score': round(composite_score, 3),
                'stability_score': round(stability_score, 3),
                'component_scores': {
                    'domain_discovery': {
                        'score': round(domain_avg, 3),
                        'stability': round(domain_stability, 3),
                        'jobs_evaluated': len(domain_scores)
                    },
                    'schema_matching': {
                        'score': round(schema_avg, 3),
                        'stability': round(schema_stability, 3),
                        'jobs_evaluated': len(schema_scores)
                    },
                    'entity_resolution': {
                        'score': round(entity_avg, 3),
                        'stability': round(entity_stability, 3),
                        'jobs_evaluated': len(entity_scores)
                    },
                    'relationship_validation': {
                        'score': round(relationship_avg, 3),
                        'stability': round(relationship_stability, 3),
                        'jobs_evaluated': len(relationship_scores)
                    }
                },
                'evaluation_grade': self._calculate_evaluation_grade(overall_evaluation)
            }
        
        finally:
            session.close()

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        similarity = dot_product / (norm1 * norm2)
        return (similarity + 1) / 2

    def _calculate_evaluation_grade(self, score: float) -> str:
        if score >= 0.95:
            return 'A+'
        elif score >= 0.90:
            return 'A'
        elif score >= 0.85:
            return 'A-'
        elif score >= 0.80:
            return 'B+'
        elif score >= 0.75:
            return 'B'
        elif score >= 0.70:
            return 'B-'
        elif score >= 0.65:
            return 'C+'
        elif score >= 0.60:
            return 'C'
        else:
            return 'D'

