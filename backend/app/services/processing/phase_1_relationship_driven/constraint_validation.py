from typing import Dict, List, Any, Set
import pandas as pd
from app.core.logging import get_logger
from app.models.relationship import Relationship, RelationshipType

logger = get_logger(__name__)


class ConstraintValidator:
    
    def __init__(self):
        self.fixes_applied = []
        self.violations_found = []
    
    def validate_and_fix_constraints(
        self,
        relationships: List[Relationship],
        job_data: Dict[int, Dict[str, Any]]
    ) -> Dict[int, pd.DataFrame]:
        
        logger.info('Phase 1.3: Starting constraint validation and repair',
                   relationship_count=len(relationships))
        
        processed_dfs = {}
        for job_id, data in job_data.items():
            processed_dfs[job_id] = data['dataframe'].copy()
        
        fk_relationships = [r for r in relationships if r.relationship_type == RelationshipType.FOREIGN_KEY]
        
        logger.info('Validating foreign key constraints',
                   fk_count=len(fk_relationships))
        
        for rel in fk_relationships:
            self._validate_referential_integrity(rel, processed_dfs, job_data)
        
        for job_id in processed_dfs:
            self._validate_uniqueness_constraints(job_id, processed_dfs[job_id], job_data.get(job_id, {}))
        
        logger.info('Constraint validation completed',
                   violations_found=len(self.violations_found),
                   fixes_applied=len(self.fixes_applied))
        
        return processed_dfs
    
    def _validate_referential_integrity(
        self,
        relationship: Relationship,
        dataframes: Dict[int, pd.DataFrame],
        job_data: Dict[int, Dict[str, Any]]
    ) -> None:
        
        child_id = relationship.source_file_id
        parent_id = relationship.target_file_id
        child_field = relationship.source_field
        parent_field = relationship.target_field
        
        if child_id not in dataframes or parent_id not in dataframes:
            return
        
        child_df = dataframes[child_id]
        parent_df = dataframes[parent_id]
        
        if child_field not in child_df.columns or parent_field not in parent_df.columns:
            return
        
        child_values = child_df[child_field].dropna()
        parent_values = set(parent_df[parent_field].dropna())
        
        invalid_refs = child_values[~child_values.isin(parent_values)]
        
        if len(invalid_refs) == 0:
            logger.info('Referential integrity validated',
                       child_field=child_field,
                       parent_field=parent_field,
                       status='PASS')
            return
        
        logger.warning('Referential integrity violations detected',
                      child_field=child_field,
                      parent_field=parent_field,
                      violation_count=len(invalid_refs),
                      sample_violations=list(invalid_refs.head(5)))
        
        for idx, invalid_value in invalid_refs.items():
            idx_value = idx[0] if isinstance(idx, tuple) else idx
            self.violations_found.append({
                'type': 'referential_integrity',
                'constraint': f'{child_field} → {parent_field}',
                'file_id': child_id,
                'field': child_field,
                'row_index': str(idx_value),
                'invalid_value': str(invalid_value),
                'reason': 'value_not_in_parent'
            })
        
        self._fix_referential_integrity_violations(
            child_df, child_field, child_id,
            parent_df, parent_field, parent_id,
            invalid_refs, relationship
        )
    
    def _fix_referential_integrity_violations(
        self,
        child_df: pd.DataFrame,
        child_field: str,
        child_id: int,
        parent_df: pd.DataFrame,
        parent_field: str,
        parent_id: int,
        invalid_refs: pd.Series,
        relationship: Relationship
    ) -> None:
        
        parent_values_list = parent_df[parent_field].dropna().tolist()
        
        fixed_count = 0
        
        for idx, invalid_value in invalid_refs.items():
            fixed = False
            idx_value = idx[0] if isinstance(idx, tuple) else idx
            
            best_match = self._find_fuzzy_match(str(invalid_value), parent_values_list)
            
            if best_match:
                child_df.loc[idx, child_field] = best_match
                fixed_count += 1
                fixed = True
                
                self.fixes_applied.append({
                    'type': 'constraint_repair',
                    'category': 'referential_integrity',
                    'method': 'fuzzy_match',
                    'file_id': child_id,
                    'field': child_field,
                    'row_index': str(idx_value),
                    'original_value': str(invalid_value),
                    'corrected_value': str(best_match),
                    'relationship_confidence': float(relationship.confidence)
                })
            
            if not fixed:
                child_df.loc[idx, child_field] = pd.NA
                fixed_count += 1
                
                self.fixes_applied.append({
                    'type': 'constraint_repair',
                    'category': 'referential_integrity',
                    'method': 'set_null',
                    'file_id': child_id,
                    'field': child_field,
                    'row_index': str(idx_value),
                    'original_value': str(invalid_value),
                    'corrected_value': 'NULL',
                    'reason': 'no_valid_match_found'
                })
        
        logger.info('Referential integrity violations repaired',
                   field=child_field,
                   violations_fixed=fixed_count,
                   method='fuzzy_match_or_null')
    
    def _find_fuzzy_match(self, value: str, valid_values: List[Any], threshold: float = 0.85) -> Any | None:
        
        from difflib import SequenceMatcher
        
        best_match = None
        best_score = 0.0
        
        value_lower = value.lower()
        
        for valid_value in valid_values:
            valid_str = str(valid_value).lower()
            
            score = SequenceMatcher(None, value_lower, valid_str).ratio()
            
            if score > best_score and score >= threshold:
                best_score = score
                best_match = valid_value
        
        if best_match:
            logger.info('Fuzzy match found',
                       original=value,
                       matched=str(best_match),
                       similarity=f"{best_score*100:.1f}%")
        
        return best_match
    
    def _validate_uniqueness_constraints(
        self,
        job_id: int,
        df: pd.DataFrame,
        job_data: Dict[str, Any]
    ) -> None:
        
        schema_detection = job_data.get('metadata', {}).get('schema_detection', {})
        fields = schema_detection.get('fields', [])
        
        unique_fields = []
        for field in fields:
            field_name = field.get('source_field')
            constraints = field.get('constraints', {})
            
            if constraints.get('unique') or constraints.get('is_primary_key'):
                unique_fields.append(field_name)
        
        for col in df.columns:
            if col.lower().endswith('_id') or col.lower() == 'id':
                if col not in unique_fields:
                    unique_fields.append(col)
        
        for field in unique_fields:
            if field not in df.columns:
                continue
            
            duplicates = df[df[field].duplicated(keep=False)]
            
            if len(duplicates) == 0:
                logger.info('Uniqueness constraint validated',
                           field=field,
                           status='PASS')
                continue
            
            duplicate_values = duplicates[field].value_counts()
            
            logger.warning('Uniqueness constraint violations detected',
                          field=field,
                          violation_count=len(duplicates),
                          unique_duplicated_values=len(duplicate_values),
                          sample_violations=list(duplicate_values.head(5).index))
            
            for value, count in duplicate_values.items():
                self.violations_found.append({
                    'type': 'uniqueness',
                    'constraint': f'{field} UNIQUE',
                    'file_id': job_id,
                    'field': field,
                    'duplicate_value': str(value),
                    'occurrence_count': int(count),
                    'reason': 'duplicate_key'
                })
            
            self._fix_uniqueness_violations(df, field, job_id, duplicates)
    
    def _fix_uniqueness_violations(
        self,
        df: pd.DataFrame,
        field: str,
        job_id: int,
        duplicates: pd.DataFrame
    ) -> None:
        
        duplicate_values = duplicates[field].unique()
        
        fixed_count = 0
        
        for dup_value in duplicate_values:
            dup_rows = df[df[field] == dup_value]
            
            if len(dup_rows) <= 1:
                continue
            
            indices_to_keep = [dup_rows.index[0]]
            indices_to_remove = dup_rows.index[1:].tolist()
            
            for idx in indices_to_remove:
                idx_value = idx[0] if isinstance(idx, tuple) else idx
                
                try:
                    row_data = df.loc[idx]
                    if isinstance(row_data, pd.DataFrame):
                        null_ratio = row_data.iloc[0].isna().sum() / len(df.columns)
                    else:
                        null_ratio = row_data.isna().sum() / len(df.columns)
                    row_is_mostly_null = null_ratio > 0.7
                except Exception as e:
                    logger.warning('Error checking null ratio for row', idx=idx, error=str(e))
                    row_is_mostly_null = False
                
                if row_is_mostly_null:
                    df.drop(idx, inplace=True)
                    fixed_count += 1
                    
                    self.fixes_applied.append({
                        'type': 'constraint_repair',
                        'category': 'uniqueness',
                        'method': 'remove_duplicate',
                        'file_id': job_id,
                        'field': field,
                        'row_index': str(idx_value),
                        'duplicate_value': str(dup_value),
                        'reason': 'mostly_null_duplicate'
                    })
                else:
                    suffix = 1
                    base_value = str(dup_value)
                    new_value = f"{base_value}_{suffix}"
                    
                    while new_value in df[field].values:
                        suffix += 1
                        new_value = f"{base_value}_{suffix}"
                    
                    df.loc[idx, field] = new_value
                    fixed_count += 1
                    
                    self.fixes_applied.append({
                        'type': 'constraint_repair',
                        'category': 'uniqueness',
                        'method': 'append_suffix',
                        'file_id': job_id,
                        'field': field,
                        'row_index': str(idx_value),
                        'original_value': str(dup_value),
                        'corrected_value': new_value,
                        'reason': 'make_unique'
                    })
        
        if fixed_count > 0:
            logger.info('Uniqueness violations repaired',
                       field=field,
                       violations_fixed=fixed_count)
    
    def get_statistics(self) -> Dict[str, Any]:
        
        violations_by_type = {}
        for violation in self.violations_found:
            vtype = violation['type']
            violations_by_type[vtype] = violations_by_type.get(vtype, 0) + 1
        
        fixes_by_category = {}
        for fix in self.fixes_applied:
            category = fix.get('category', 'unknown')
            fixes_by_category[category] = fixes_by_category.get(category, 0) + 1
        
        return {
            'total_violations_found': len(self.violations_found),
            'violations_by_type': violations_by_type,
            'total_fixes_applied': len(self.fixes_applied),
            'fixes_by_category': fixes_by_category,
            'fields_validated': len(set(v['field'] for v in self.violations_found)),
            'fix_rate': f"{len(self.fixes_applied)/len(self.violations_found)*100:.1f}%" if self.violations_found else "N/A"
        }

