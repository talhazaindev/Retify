from typing import Dict, List, Any, Set, Tuple
import pandas as pd
from collections import defaultdict
from app.core.logging import get_logger
from app.models.relationship import Relationship, RelationshipType

logger = get_logger(__name__)


class SchemaMerger:
    
    def __init__(self):
        self.unified_schema = {}
        self.field_mappings = {}
        self.common_fields = []
        self.unique_fields = []
    
    def create_unified_schema(
        self,
        job_data: Dict[int, Dict[str, Any]],
        relationships: List[Relationship]
    ) -> Dict[str, Any]:
        
        logger.info('Phase 4.1: Creating unified schema from multiple datasets',
                   dataset_count=len(job_data),
                   relationship_count=len(relationships))
        
        all_fields = self._collect_all_fields(job_data)
        
        equivalence_groups = self._group_equivalent_fields(relationships)
        
        self.common_fields = self._identify_common_fields(all_fields, equivalence_groups)
        
        self.unique_fields = self._identify_unique_fields(all_fields, self.common_fields, equivalence_groups)
        
        self.unified_schema = self._build_unified_schema(
            job_data, self.common_fields, self.unique_fields, equivalence_groups
        )
        
        self._create_field_mappings(equivalence_groups)
        
        logger.info('Unified schema created',
                   common_fields=len(self.common_fields),
                   unique_fields=len(self.unique_fields),
                   total_unified_fields=len(self.unified_schema))
        
        return {
            'schema': self.unified_schema,
            'common_fields': self.common_fields,
            'unique_fields': self.unique_fields,
            'field_mappings': self.field_mappings
        }
    
    def _collect_all_fields(
        self,
        job_data: Dict[int, Dict[str, Any]]
    ) -> Dict[int, List[str]]:
        
        all_fields = {}
        
        for job_id, data in job_data.items():
            df = data['dataframe']
            all_fields[job_id] = list(df.columns)
        
        logger.info('Collected fields from all datasets',
                   total_datasets=len(all_fields),
                   field_counts={job_id: len(fields) for job_id, fields in all_fields.items()})
        
        return all_fields
    
    def _group_equivalent_fields(
        self,
        relationships: List[Relationship]
    ) -> List[Set[Tuple[int, str]]]:
        
        equivalence_rels = [
            r for r in relationships
            if r.relationship_type == RelationshipType.EQUIVALENCE
        ]
        
        logger.info('Grouping equivalent fields',
                   equivalence_relationships=len(equivalence_rels))
        
        field_to_group = {}
        groups = []
        
        for rel in equivalence_rels:
            source_key = (rel.source_file_id, rel.source_field)
            target_key = (rel.target_file_id, rel.target_field)
            
            source_group = field_to_group.get(source_key)
            target_group = field_to_group.get(target_key)
            
            if source_group is None and target_group is None:
                new_group = {source_key, target_key}
                groups.append(new_group)
                field_to_group[source_key] = new_group
                field_to_group[target_key] = new_group
            
            elif source_group is None:
                target_group.add(source_key)
                field_to_group[source_key] = target_group
            
            elif target_group is None:
                source_group.add(target_key)
                field_to_group[target_key] = source_group
            
            elif source_group != target_group:
                merged_group = source_group | target_group
                groups.remove(source_group)
                groups.remove(target_group)
                groups.append(merged_group)
                
                for key in merged_group:
                    field_to_group[key] = merged_group
        
        logger.info('Equivalent field groups created',
                   group_count=len(groups),
                   sample_groups=[list(g)[:3] for g in groups[:3]])
        
        return groups
    
    def _identify_common_fields(
        self,
        all_fields: Dict[int, List[str]],
        equivalence_groups: List[Set[Tuple[int, str]]]
    ) -> List[str]:
        
        common_fields = []
        
        for group in equivalence_groups:
            if len(group) >= 2:
                representative = list(group)[0]
                canonical_name = self._choose_canonical_name(group)
                common_fields.append(canonical_name)
        
        logger.info('Common fields identified',
                   common_field_count=len(common_fields),
                   sample_fields=common_fields[:5])
        
        return common_fields
    
    def _identify_unique_fields(
        self,
        all_fields: Dict[int, List[str]],
        common_fields: List[str],
        equivalence_groups: List[Set[Tuple[int, str]]]
    ) -> List[Dict[str, Any]]:
        
        grouped_field_keys = set()
        for group in equivalence_groups:
            grouped_field_keys.update(group)
        
        unique_fields = []
        
        for job_id, fields in all_fields.items():
            for field in fields:
                field_key = (job_id, field)
                
                if field_key not in grouped_field_keys:
                    unique_fields.append({
                        'source_job_id': job_id,
                        'source_field': field,
                        'unified_name': f"{field}_from_job{job_id}"
                    })
        
        logger.info('Unique fields identified',
                   unique_field_count=len(unique_fields),
                   sample_fields=[f['unified_name'] for f in unique_fields[:5]])
        
        return unique_fields
    
    def _build_unified_schema(
        self,
        job_data: Dict[int, Dict[str, Any]],
        common_fields: List[str],
        unique_fields: List[Dict[str, Any]],
        equivalence_groups: List[Set[Tuple[int, str]]]
    ) -> Dict[str, Any]:
        
        unified_schema = {}
        
        for common_field in common_fields:
            group = self._find_group_for_field(common_field, equivalence_groups)
            
            if group:
                field_info = self._analyze_field_from_group(group, job_data)
                unified_schema[common_field] = {
                    'type': 'common',
                    'data_type': field_info['data_type'],
                    'sources': field_info['sources'],
                    'nullable': field_info['nullable']
                }
        
        for unique_field_info in unique_fields:
            unified_name = unique_field_info['unified_name']
            source_job_id = unique_field_info['source_job_id']
            source_field = unique_field_info['source_field']
            
            df = job_data[source_job_id]['dataframe']
            
            if source_field in df.columns:
                data_type = str(df[source_field].dtype)
                nullable = df[source_field].isna().any()
                
                unified_schema[unified_name] = {
                    'type': 'unique',
                    'data_type': data_type,
                    'source_job_id': source_job_id,
                    'source_field': source_field,
                    'nullable': nullable
                }
        
        return unified_schema
    
    def _choose_canonical_name(self, group: Set[Tuple[int, str]]) -> str:
        
        field_names = [field_name for _, field_name in group]
        
        name_counts = {}
        for name in field_names:
            base_name = name.lower().replace('_', '').replace(' ', '')
            name_counts[base_name] = name_counts.get(base_name, []) + [name]
        
        most_common_base = max(name_counts.items(), key=lambda x: len(x[1]))[0]
        candidates = name_counts[most_common_base]
        
        shortest = min(candidates, key=len)
        
        return shortest
    
    def _find_group_for_field(
        self,
        field_name: str,
        equivalence_groups: List[Set[Tuple[int, str]]]
    ) -> Set[Tuple[int, str]]:
        
        for group in equivalence_groups:
            for _, fname in group:
                if fname == field_name or fname.lower() == field_name.lower():
                    return group
        
        return set()
    
    def _analyze_field_from_group(
        self,
        group: Set[Tuple[int, str]],
        job_data: Dict[int, Dict[str, Any]]
    ) -> Dict[str, Any]:
        
        data_types = []
        sources = []
        nullables = []
        
        for job_id, field_name in group:
            if job_id in job_data:
                df = job_data[job_id]['dataframe']
                
                if field_name in df.columns:
                    data_types.append(str(df[field_name].dtype))
                    sources.append({'job_id': job_id, 'field_name': field_name})
                    nullables.append(df[field_name].isna().any())
        
        most_common_type = max(set(data_types), key=data_types.count) if data_types else 'object'
        
        return {
            'data_type': most_common_type,
            'sources': sources,
            'nullable': any(nullables)
        }
    
    def _create_field_mappings(
        self,
        equivalence_groups: List[Set[Tuple[int, str]]]
    ) -> None:
        
        for group in equivalence_groups:
            canonical_name = self._choose_canonical_name(group)
            
            for job_id, field_name in group:
                key = f"{job_id}:{field_name}"
                self.field_mappings[key] = canonical_name
        
        logger.info('Field mappings created',
                   mapping_count=len(self.field_mappings))
    
    def get_statistics(self) -> Dict[str, Any]:
        
        return {
            'total_unified_fields': len(self.unified_schema),
            'common_fields': len(self.common_fields),
            'unique_fields': len(self.unique_fields),
            'field_mappings': len(self.field_mappings),
            'common_field_percentage': f"{len(self.common_fields)/len(self.unified_schema)*100:.1f}%" if self.unified_schema else "0%"
        }

