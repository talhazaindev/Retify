from typing import Dict, List, Any, Tuple, Set
import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from app.core.logging import get_logger
from app.models.relationship import Relationship

logger = get_logger(__name__)


class AnomalyDetector:
    
    def __init__(self):
        self.fixes_applied = []
        self.anomalies_detected = []
        self.scaler = StandardScaler()
    
    def detect_and_fix_anomalies(
        self,
        job_data: Dict[int, Dict[str, Any]],
        relationships: List[Relationship]
    ) -> Dict[int, pd.DataFrame]:
        
        logger.info('Phase 3.1: Starting ML-based anomaly detection and repair')
        
        processed_dfs = {}
        for job_id, data in job_data.items():
            processed_dfs[job_id] = data['dataframe'].copy()
        
        total_anomalies_fixed = 0
        
        for job_id, df in processed_dfs.items():
            job_metadata = job_data[job_id].get('metadata', {})
            
            numeric_anomalies = self._detect_numeric_anomalies(df, job_id, job_metadata)
            total_anomalies_fixed += numeric_anomalies
            
            categorical_anomalies = self._detect_categorical_anomalies(df, job_id, job_metadata)
            total_anomalies_fixed += categorical_anomalies
            
            contextual_anomalies = self._detect_contextual_anomalies(
                df, job_id, relationships, processed_dfs
            )
            total_anomalies_fixed += contextual_anomalies
        
        logger.info('Anomaly detection and repair completed',
                   total_anomalies_fixed=total_anomalies_fixed,
                   anomalies_detected=len(self.anomalies_detected),
                   fixes_applied=len(self.fixes_applied))
        
        return processed_dfs
    
    def _detect_numeric_anomalies(
        self,
        df: pd.DataFrame,
        job_id: int,
        job_metadata: Dict[str, Any]
    ) -> int:
        
        numeric_columns = df.select_dtypes(include=[np.number]).columns.tolist()
        
        if not numeric_columns:
            logger.info('No numeric columns for anomaly detection', job_id=job_id)
            return 0
        
        logger.info('Detecting numeric anomalies',
                   job_id=job_id,
                   numeric_columns=len(numeric_columns))
        
        total_fixed = 0
        
        for column in numeric_columns:
            non_null = df[column].dropna()
            
            if len(non_null) < 10:
                continue
            
            fixed = self._detect_and_fix_column_anomalies(df, column, job_id, 'numeric')
            total_fixed += fixed
        
        return total_fixed
    
    def _detect_and_fix_column_anomalies(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int,
        column_type: str
    ) -> int:
        
        non_null_data = df[column].dropna()
        
        if len(non_null_data) < 10:
            return 0
        
        try:
            X = non_null_data.values.reshape(-1, 1)
            
            contamination = min(0.1, max(0.01, 5 / len(X)))
            
            iso_forest = IsolationForest(
                contamination=contamination,
                random_state=42,
                n_estimators=100
            )
            
            predictions = iso_forest.fit_predict(X)
            
            anomaly_indices = non_null_data.index[predictions == -1].tolist()
            
            if not anomaly_indices:
                return 0
            
            logger.info('Anomalies detected using Isolation Forest',
                       column=column,
                       job_id=job_id,
                       anomaly_count=len(anomaly_indices),
                       contamination_rate=f"{len(anomaly_indices)/len(non_null_data)*100:.1f}%")
            
            for idx in anomaly_indices:
                self.anomalies_detected.append({
                    'type': 'numeric_anomaly',
                    'method': 'isolation_forest',
                    'field': column,
                    'file_id': job_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'anomalous_value': float(df.loc[idx, column]),
                    'column_type': column_type
                })
            
            fixed = self._fix_numeric_anomalies(df, column, job_id, anomaly_indices)
            
            return fixed
        
        except Exception as e:
            logger.warning('Isolation Forest anomaly detection failed',
                          column=column,
                          job_id=job_id,
                          error=str(e))
            return 0
    
    def _fix_numeric_anomalies(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int,
        anomaly_indices: List[int]
    ) -> int:
        
        normal_values = df[column].copy()
        normal_values.loc[anomaly_indices] = np.nan
        
        q1 = normal_values.quantile(0.25)
        q3 = normal_values.quantile(0.75)
        iqr = q3 - q1
        
        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr
        
        fixed_count = 0
        
        for idx in anomaly_indices:
            original_value = df.loc[idx, column]
            
            if original_value < lower_bound:
                capped_value = lower_bound
            elif original_value > upper_bound:
                capped_value = upper_bound
            else:
                capped_value = normal_values.median()
            
            df.loc[idx, column] = capped_value
            fixed_count += 1
            
            self.fixes_applied.append({
                'type': 'anomaly_fix',
                'method': 'iqr_capping',
                'field': column,
                'file_id': job_id,
                'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                'original_value': float(original_value),
                'fixed_value': float(capped_value),
                'bounds': {
                    'lower': float(lower_bound),
                    'upper': float(upper_bound)
                }
            })
        
        logger.info('Numeric anomalies fixed via IQR capping',
                   column=column,
                   fixed_count=fixed_count,
                   lower_bound=float(lower_bound),
                   upper_bound=float(upper_bound))
        
        return fixed_count
    
    def _detect_categorical_anomalies(
        self,
        df: pd.DataFrame,
        job_id: int,
        job_metadata: Dict[str, Any]
    ) -> int:
        
        categorical_columns = df.select_dtypes(include=['object', 'category']).columns.tolist()
        
        if not categorical_columns:
            return 0
        
        logger.info('Detecting categorical anomalies',
                   job_id=job_id,
                   categorical_columns=len(categorical_columns))
        
        total_fixed = 0
        
        for column in categorical_columns:
            non_null = df[column].dropna()
            
            if len(non_null) < 10:
                continue
            
            unique_ratio = len(non_null.unique()) / len(non_null)
            
            if unique_ratio > 0.5:
                continue
            
            value_counts = df[column].value_counts()
            total_values = len(df[column].dropna())
            
            frequency_threshold = 0.01
            
            rare_values = value_counts[value_counts / total_values < frequency_threshold].index.tolist()
            
            if not rare_values:
                continue
            
            logger.info('Rare categorical values detected',
                       column=column,
                       job_id=job_id,
                       rare_count=len(rare_values),
                       sample_rare=rare_values[:5])
            
            for rare_value in rare_values:
                anomaly_indices = df[df[column] == rare_value].index.tolist()
                
                for idx in anomaly_indices:
                    self.anomalies_detected.append({
                        'type': 'categorical_anomaly',
                        'method': 'frequency_analysis',
                        'field': column,
                        'file_id': job_id,
                        'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                        'anomalous_value': str(rare_value),
                        'frequency': float(value_counts[rare_value] / total_values)
                    })
            
            fixed = self._fix_categorical_anomalies(df, column, job_id, rare_values)
            total_fixed += fixed
        
        return total_fixed
    
    def _fix_categorical_anomalies(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int,
        rare_values: List[Any]
    ) -> int:
        
        value_counts = df[column].value_counts()
        most_common_value = value_counts.index[0]
        
        fixed_count = 0
        
        for rare_value in rare_values:
            anomaly_indices = df[df[column] == rare_value].index.tolist()
            
            for idx in anomaly_indices:
                df.loc[idx, column] = most_common_value
                fixed_count += 1
                
                self.fixes_applied.append({
                    'type': 'anomaly_fix',
                    'method': 'replace_with_mode',
                    'field': column,
                    'file_id': job_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'original_value': str(rare_value),
                    'fixed_value': str(most_common_value)
                })
        
        logger.info('Categorical anomalies fixed',
                   column=column,
                   fixed_count=fixed_count,
                   replacement_value=str(most_common_value))
        
        return fixed_count
    
    def _detect_contextual_anomalies(
        self,
        df: pd.DataFrame,
        job_id: int,
        relationships: List[Relationship],
        all_dataframes: Dict[int, pd.DataFrame]
    ) -> int:
        
        related_rels = [
            r for r in relationships
            if r.source_file_id == job_id or r.target_file_id == job_id
        ]
        
        if not related_rels:
            return 0
        
        logger.info('Detecting contextual anomalies via relationships',
                   job_id=job_id,
                   relationship_count=len(related_rels))
        
        total_fixed = 0
        
        for rel in related_rels:
            if rel.source_file_id == job_id:
                source_field = rel.source_field
                target_id = rel.target_file_id
                target_field = rel.target_field
                
                if target_id not in all_dataframes:
                    continue
                
                target_df = all_dataframes[target_id]
                
                if source_field not in df.columns or target_field not in target_df.columns:
                    continue
                
                fixed = self._fix_contextual_anomalies_via_relationship(
                    df, source_field, job_id,
                    target_df, target_field, target_id
                )
                
                total_fixed += fixed
        
        return total_fixed
    
    def _fix_contextual_anomalies_via_relationship(
        self,
        df: pd.DataFrame,
        field: str,
        job_id: int,
        ref_df: pd.DataFrame,
        ref_field: str,
        ref_job_id: int
    ) -> int:
        
        if not pd.api.types.is_numeric_dtype(df[field]) or not pd.api.types.is_numeric_dtype(ref_df[ref_field]):
            return 0
        
        ref_median = ref_df[ref_field].median()
        ref_std = ref_df[ref_field].std()
        
        if pd.isna(ref_std) or ref_std == 0:
            return 0
        
        threshold = 3
        
        anomalous_mask = (df[field] - ref_median).abs() > (threshold * ref_std)
        anomaly_indices = df[anomalous_mask].index.tolist()
        
        if not anomaly_indices:
            return 0
        
        logger.info('Contextual anomalies detected via relationship',
                   field=field,
                   job_id=job_id,
                   anomaly_count=len(anomaly_indices),
                   reference_median=float(ref_median),
                   reference_std=float(ref_std))
        
        fixed_count = 0
        
        for idx in anomaly_indices:
            original_value = df.loc[idx, field]
            
            df.loc[idx, field] = ref_median
            fixed_count += 1
            
            self.fixes_applied.append({
                'type': 'anomaly_fix',
                'method': 'contextual_replacement',
                'field': field,
                'file_id': job_id,
                'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                'original_value': float(original_value),
                'fixed_value': float(ref_median),
                'reference_file_id': ref_job_id,
                'reference_field': ref_field
            })
        
        logger.info('Contextual anomalies fixed',
                   field=field,
                   fixed_count=fixed_count)
        
        return fixed_count
    
    def get_statistics(self) -> Dict[str, Any]:
        
        fixes_by_method = {}
        for fix in self.fixes_applied:
            method = fix.get('method', 'unknown')
            fixes_by_method[method] = fixes_by_method.get(method, 0) + 1
        
        anomalies_by_type = {}
        for anomaly in self.anomalies_detected:
            atype = anomaly.get('type', 'unknown')
            anomalies_by_type[atype] = anomalies_by_type.get(atype, 0) + 1
        
        return {
            'total_anomalies_detected': len(self.anomalies_detected),
            'total_anomalies_fixed': len(self.fixes_applied),
            'anomalies_by_type': anomalies_by_type,
            'fixes_by_method': fixes_by_method,
            'fields_affected': len(set(f['field'] for f in self.fixes_applied)),
            'fix_rate': f"{len(self.fixes_applied)/len(self.anomalies_detected)*100:.1f}%" if self.anomalies_detected else "N/A"
        }

