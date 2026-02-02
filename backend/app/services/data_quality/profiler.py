
import json
from typing import Any, Dict, List

import pandas as pd

from app.core.logging import get_logger

logger = get_logger(__name__)


class DataProfiler:

    def profile(self, df: pd.DataFrame) -> Dict[str, Any]:
        logger.info("Profiling started", 
                   rows=len(df), 
                   columns=len(df.columns),
                   column_names=list(df.columns) if not df.empty else [])
        
        if df.empty:
            logger.warning("DataFrame is empty, returning empty profile")
            return {
                "shape": {"rows": 0, "columns": 0},
                "columns": {},
                "quality_issues": [],
            }
        
        profile = {
            "shape": {"rows": len(df), "columns": len(df.columns)},
            "columns": {},
            "quality_issues": [],
        }

        for col in df.columns:
            col_profile = self._profile_column(df[col])
            profile["columns"][col] = col_profile

        total_cells = len(df) * len(df.columns)
        non_null_cells = df.notna().sum().sum()
        completeness_score = (non_null_cells / total_cells * 100) if total_cells > 0 else 0
        profile["completeness_score"] = completeness_score
        
        logger.info("Starting issue detection", total_columns=len(df.columns))
        issues = self._detect_issues(df)
        profile["quality_issues"] = issues
        
        logger.info("Profiling completed", 
                   total_issues=len(issues),
                   completeness_score=completeness_score,
                   issues_by_type={issue.get("type"): sum(1 for i in issues if i.get("type") == issue.get("type")) for issue in issues})
        
        return profile

    def _profile_column(self, series: pd.Series) -> Dict[str, Any]:
        try:
            unique_count = int(series.nunique())
        except TypeError:
            logger.warning("Column contains unhashable types, converting to string for profiling",
                         column=series.name if hasattr(series, 'name') else 'unknown')
            series_str = series.astype(str)
            unique_count = int(series_str.nunique())
        
        try:
            sample_values = series.dropna().head(5).tolist()
            sample_values = [
                json.dumps(v) if isinstance(v, (list, dict)) else v 
                for v in sample_values
            ]
        except (TypeError, ValueError):
            sample_values = [str(v) for v in series.dropna().head(5).tolist()]
        
        profile = {
            "dtype": str(series.dtype),
            "null_count": int(series.isna().sum()),
            "null_percentage": float(series.isna().sum() / len(series) * 100),
            "unique_count": unique_count,
            "sample_values": sample_values,
        }

        if pd.api.types.is_numeric_dtype(series):
            profile["numeric_stats"] = {
                "mean": float(series.mean()) if not series.empty else None,
                "median": float(series.median()) if not series.empty else None,
                "std": float(series.std()) if not series.empty else None,
                "min": float(series.min()) if not series.empty else None,
                "max": float(series.max()) if not series.empty else None,
            }

        if pd.api.types.is_string_dtype(series) or series.dtype == "object":
            profile["string_stats"] = {
                "avg_length": float(series.astype(str).str.len().mean()) if not series.empty else None,
                "min_length": int(series.astype(str).str.len().min()) if not series.empty else None,
                "max_length": int(series.astype(str).str.len().max()) if not series.empty else None,
            }

        return profile

    def _detect_issues(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        import re
        issues = []
        
        logger.info("Starting issue detection", 
                   total_rows=len(df), 
                   total_columns=len(df.columns),
                   columns=list(df.columns))

        for col in df.columns:
            null_pct = df[col].isna().sum() / len(df) * 100
            if null_pct > 10:
                issues.append(
                    {
                        "type": "high_null_percentage",
                        "column": col,
                        "severity": "high" if null_pct > 50 else "medium" if null_pct > 20 else "low",
                        "message": f"Column {col} has {null_pct:.1f}% null values",
                    }
                )

        duplicate_count = df.duplicated().sum()
        if duplicate_count > 0:
            issues.append(
                {
                    "type": "duplicates",
                    "severity": "medium",
                    "message": f"Found {duplicate_count} duplicate rows",
                }
            )

        for col in df.select_dtypes(include=["number"]).columns:
            try:
                from sklearn.ensemble import IsolationForest
                from sklearn.preprocessing import StandardScaler
                
                numeric_data = df[col].dropna().values.reshape(-1, 1)
                if len(numeric_data) < 10:
                    continue
                
                scaler = StandardScaler()
                numeric_data_scaled = scaler.fit_transform(numeric_data)
                
                isolation_forest = IsolationForest(
                    contamination=0.1,
                    random_state=42,
                    n_estimators=100
                )
                outlier_labels = isolation_forest.fit_predict(numeric_data_scaled)
                outlier_count = (outlier_labels == -1).sum()
                
                if outlier_count > 0:
                    outlier_pct = (outlier_count / len(numeric_data)) * 100
                    severity = "high" if outlier_pct > 20 else "medium" if outlier_pct > 10 else "low"
                    
                    issues.append({
                        "type": "outliers",
                        "column": col,
                        "severity": severity,
                        "message": f"Column {col} has {outlier_count} outliers detected using Isolation Forest ({outlier_pct:.1f}% of values)",
                        "outlier_count": int(outlier_count),
                        "outlier_percentage": float(outlier_pct),
                        "detection_method": "isolation_forest"
                    })
            except ImportError:
                Q1 = df[col].quantile(0.25)
                Q3 = df[col].quantile(0.75)
                IQR = Q3 - Q1
                if IQR > 0:
                    outliers = df[(df[col] < Q1 - 1.5 * IQR) | (df[col] > Q3 + 1.5 * IQR)]
                    if len(outliers) > 0:
                        issues.append({
                            "type": "outliers",
                            "column": col,
                            "severity": "low",
                            "message": f"Column {col} has {len(outliers)} potential outliers (IQR method - scikit-learn not available)",
                            "detection_method": "iqr_fallback"
                        })
            except Exception as e:
                logger.warning("Outlier detection failed, using IQR fallback", column=col, error=str(e))
                Q1 = df[col].quantile(0.25)
                Q3 = df[col].quantile(0.75)
                IQR = Q3 - Q1
                if IQR > 0:
                    outliers = df[(df[col] < Q1 - 1.5 * IQR) | (df[col] > Q3 + 1.5 * IQR)]
                    if len(outliers) > 0:
                        issues.append({
                            "type": "outliers",
                            "column": col,
                            "severity": "low",
                            "message": f"Column {col} has {len(outliers)} potential outliers (IQR method)",
                            "detection_method": "iqr_fallback"
                        })

        for col in df.columns:
            col_issues = self._check_column_formats(df[col], col)
            issues.extend(col_issues)
        
        enhanced_issues = self._detect_enhanced_profiling_issues(df)
        issues.extend(enhanced_issues)

        logger.info("Issue detection completed", 
                   total_issues=len(issues),
                   issue_types=[issue.get("type") for issue in issues])
        
        return issues

    def _check_column_formats(self, series: pd.Series, col_name: str) -> List[Dict[str, Any]]:
        import re
        issues = []
        
        if series.isna().sum() / len(series) > 0.8:
            return issues
        
        non_null = series.dropna().astype(str)
        if len(non_null) == 0:
            return issues
        
        if any(keyword in col_name.lower() for keyword in ['price', 'amount', 'cost', 'value', 'currency', 'gross_amount', 'unit_price']):
            currency_patterns = {
                'with_symbol_prefix': 0,  # $100, USD 100
                'with_symbol_suffix': 0,  # 100USD, 100 PKR
                'numeric_only': 0,  # 100
                'mixed': 0  # Other formats
            }
            
            for value in non_null.head(100):
                value_str = str(value).strip()
                if re.search(r'^[A-Z]{3}\s*\d', value_str, re.IGNORECASE):  # USD 100, PKR 5.87
                    currency_patterns['with_symbol_prefix'] += 1
                elif re.search(r'\d.*[A-Z]{3}$', value_str, re.IGNORECASE):  # 100USD, 60.46USD
                    currency_patterns['with_symbol_suffix'] += 1
                elif re.match(r'^[\d.,]+$', value_str):  # 100, 100.50
                    currency_patterns['numeric_only'] += 1
                else:
                    currency_patterns['mixed'] += 1
            
            formats_found = sum(1 for count in currency_patterns.values() if count > 0)
            if formats_found > 1:
                issues.append({
                    "type": "inconsistent_format",
                    "column": col_name,
                    "severity": "high",
                    "message": f"Column {col_name} has inconsistent currency formats (mixed formats detected)",
                })

        if any(keyword in col_name.lower() for keyword in ['date', 'time', 'timestamp', 'created_at', 'txn_ts', 'last_event']):
            date_patterns = {
                'iso_with_t': 0,  # 2024-11-11T07:51:00
                'iso_with_space': 0,  # 2024-11-25 04:48:00
                'slash_format': 0,  # 2024/11/12 23:30:00
                'other': 0
            }
            
            for value in non_null.head(100):
                value_str = str(value).strip()
                if re.search(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}', value_str):
                    date_patterns['iso_with_t'] += 1
                elif re.search(r'\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}', value_str):
                    date_patterns['iso_with_space'] += 1
                elif re.search(r'\d{4}/\d{2}/\d{2}', value_str):
                    date_patterns['slash_format'] += 1
                else:
                    date_patterns['other'] += 1
            
            formats_found = sum(1 for count in date_patterns.values() if count > 0)
            if formats_found > 1:
                issues.append({
                    "type": "inconsistent_format",
                    "column": col_name,
                    "severity": "high",
                    "message": f"Column {col_name} has inconsistent date formats (mixed formats detected)",
                })

        if pd.api.types.is_numeric_dtype(series):
            non_numeric_count = 0
            for value in non_null.head(100):
                try:
                    float(str(value).replace(',', '').replace('$', '').replace('USD', '').replace('PKR', '').replace('AED', '').replace('EUR', '').replace('MXN', '').strip())
                except:
                    non_numeric_count += 1
            
            if non_numeric_count > len(non_null.head(100)) * 0.1:
                issues.append({
                    "type": "mixed_data_types",
                    "column": col_name,
                    "severity": "high",
                    "message": f"Column {col_name} is numeric but contains {non_numeric_count} non-numeric values",
                })
        else:
            numeric_like = 0
            for value in non_null.head(100):
                value_str = str(value).strip()
                if re.match(r'^[\d.,]+$', value_str) or re.match(r'^[\d.,]+\s*[A-Z]{3}$', value_str, re.IGNORECASE):
                    numeric_like += 1
            
            if numeric_like > len(non_null.head(100)) * 0.5:
                issues.append({
                    "type": "potential_type_mismatch",
                    "column": col_name,
                    "severity": "medium",
                    "message": f"Column {col_name} appears to contain numeric data but is stored as text",
                })

        empty_string_count = (series.astype(str).str.strip() == '').sum()
        if empty_string_count > 0:
            empty_pct = empty_string_count / len(series) * 100
            if empty_pct > 10:
                issues.append({
                    "type": "empty_strings",
                    "column": col_name,
                    "severity": "medium" if empty_pct > 30 else "low",
                    "message": f"Column {col_name} has {empty_string_count} empty string values ({empty_pct:.1f}%)",
                })

        return issues

    def _detect_enhanced_profiling_issues(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        
        total_cells = len(df) * len(df.columns)
        non_null_cells = df.notna().sum().sum()
        completeness_score = (non_null_cells / total_cells * 100) if total_cells > 0 else 0
        
        if completeness_score < 80:
            issues.append({
                "type": "profiling_completeness",
                "subtype": "low_completeness_score",
                "severity": "high" if completeness_score < 50 else "medium",
                "message": f"Overall data completeness is {completeness_score:.1f}% (below 80% threshold)",
                "affected_count": total_cells - non_null_cells,
                "affected_percentage": 100 - completeness_score,
            })
        
        for col in df.columns:
            unique_count = df[col].nunique()
            total_count = len(df[col].dropna())
            if total_count > 0:
                uniqueness_ratio = (unique_count / total_count) * 100
                
                if uniqueness_ratio < 10 and total_count > 10:
                    issues.append({
                        "type": "profiling_uniqueness",
                        "subtype": "low_uniqueness",
                        "severity": "medium",
                        "column": col,
                        "message": f"Column {col} has low uniqueness ratio ({uniqueness_ratio:.1f}%) - many duplicate values",
                        "affected_count": total_count - unique_count,
                        "affected_percentage": 100 - uniqueness_ratio,
                    })
                
                if uniqueness_ratio > 95 and total_count > 100:
                    is_id_like = any(keyword in col.lower() for keyword in ['id', 'code', 'key', 'uuid', 'identifier'])
                    if not is_id_like:
                        issues.append({
                            "type": "profiling_cardinality",
                            "subtype": "high_cardinality",
                            "severity": "low",
                            "column": col,
                            "message": f"Column {col} has very high cardinality ({uniqueness_ratio:.1f}% unique) - might be an ID field",
                            "affected_count": unique_count,
                            "affected_percentage": uniqueness_ratio,
                        })
        
        duplicate_columns = []
        for i, col1 in enumerate(df.columns):
            for col2 in df.columns[i+1:]:
                if df[col1].equals(df[col2]):
                    duplicate_columns.append((col1, col2))
        
        if duplicate_columns:
            issues.append({
                "type": "profiling_duplicate_columns",
                "subtype": "identical_columns",
                "severity": "medium",
                "message": f"Found {len(duplicate_columns)} pairs of duplicate columns with identical data",
                "affected_count": len(duplicate_columns) * 2,
                "examples": [f"{col1} = {col2}" for col1, col2 in duplicate_columns[:5]],
            })
        
        syntax_errors = []
        for col in df.columns:
            if df[col].dtype == 'object':
                sample = df[col].dropna().head(100)
                for idx, value in sample.items():
                    value_str = str(value)
                    if value_str.count('"') % 2 != 0:  # Unmatched quotes
                        syntax_errors.append({
                            "column": col,
                            "row": idx,
                            "issue": "unmatched_quotes",
                            "value": value_str[:50]
                        })
                    elif value_str.count('(') != value_str.count(')'):  # Unmatched parentheses
                        syntax_errors.append({
                            "column": col,
                            "row": idx,
                            "issue": "unmatched_parentheses",
                            "value": value_str[:50]
                        })
        
        if syntax_errors:
            issues.append({
                "type": "profiling_syntax_errors",
                "subtype": "malformed_data",
                "severity": "medium",
                "message": f"Found {len(syntax_errors)} potential syntax errors (unmatched quotes/parentheses)",
                "affected_count": len(syntax_errors),
                "examples": [f"{err['column']}: {err['issue']}" for err in syntax_errors[:5]],
            })
        
        return issues

    def generate_llm_commentary(
        self, 
        profile: Dict[str, Any], 
        llm_client=None
    ) -> str:
        if not llm_client:
            logger.info("LLM client not provided, using local commentary")
            return self._generate_local_commentary(profile)
        try:
            logger.info("Generating LLM commentary on profiling results")
            shape = profile.get("shape", {})
            completeness = profile.get("completeness_score", 0)
            issues = profile.get("quality_issues", [])
            issues_by_type = {}
            for issue in issues:
                issue_type = issue.get("type", "unknown")
                issues_by_type[issue_type] = issues_by_type.get(issue_type, 0) + 1
            columns_summary = []
            for col_name, col_profile in profile.get("columns", {}).items():
                columns_summary.append({
                    "name": col_name,
                    "dtype": col_profile.get("dtype"),
                    "null_percentage": col_profile.get("null_percentage", 0),
                    "unique_count": col_profile.get("unique_count", 0),
                })
            system_prompt = """You are a data analyst. Provide clear, concise, actionable insights from data profiling results.

Focus on:
- Key findings and patterns
- Data quality concerns
- Actionable recommendations
- Notable statistics

Be specific and reference actual numbers and percentages. Use plain language that non-technical users can understand."""

            user_prompt = f"""Analyze these data profiling results and provide insights:

Dataset Shape: {shape.get('rows', 0)} rows, {shape.get('columns', 0)} columns
Overall Completeness: {completeness:.1f}%

Issues Found: {len(issues)} total
Issues by Type: {issues_by_type}

Column Summary (first 10):
{json.dumps(columns_summary[:10], indent=2)}

Top Issues (first 5):
{json.dumps(issues[:5], indent=2) if issues else "No issues found"}

Provide a clear, concise analysis with actionable insights."""

            commentary = llm_client.generate(user_prompt, system_prompt=system_prompt, temperature=0.3)
            
            logger.info("LLM commentary generated", length=len(commentary))
            return commentary
        except Exception as e:
            logger.warning("LLM commentary generation failed, using local fallback", error=str(e))
        logger.info("Generating local commentary on profiling results")
        return self._generate_local_commentary(profile)
        
    def _generate_local_commentary(self, profile: Dict[str, Any]) -> str:
        shape = profile.get("shape", {})
        rows = shape.get("rows", 0)
        columns = shape.get("columns", 0)
        completeness = profile.get("completeness_score", 0)
        issues = profile.get("quality_issues", [])
        
        critical_issues = [i for i in issues if i.get("severity") == "critical"]
        high_issues = [i for i in issues if i.get("severity") == "high"]
        medium_issues = [i for i in issues if i.get("severity") == "medium"]
        low_issues = [i for i in issues if i.get("severity") == "low"]
        
        issues_by_type = {}
        for issue in issues:
            issue_type = issue.get("type", "unknown")
            issues_by_type[issue_type] = issues_by_type.get(issue_type, 0) + 1
        
        commentary_parts = []
        
        commentary_parts.append(f"Dataset Analysis: {rows:,} rows × {columns} columns")
        commentary_parts.append(f"Data Completeness: {completeness:.1f}%")
        
        if issues:
            commentary_parts.append(f"\nFound {len(issues)} data quality issues:")
            if critical_issues:
                commentary_parts.append(f"  • {len(critical_issues)} critical issues requiring immediate attention")
            if high_issues:
                commentary_parts.append(f"  • {len(high_issues)} high-priority issues")
            if medium_issues:
                commentary_parts.append(f"  • {len(medium_issues)} medium-priority issues")
            if low_issues:
                commentary_parts.append(f"  • {len(low_issues)} low-priority issues")
            
            if issues_by_type:
                top_types = sorted(issues_by_type.items(), key=lambda x: x[1], reverse=True)[:3]
                commentary_parts.append(f"\nMost common issue types:")
                for issue_type, count in top_types:
                    commentary_parts.append(f"  • {issue_type}: {count} occurrence(s)")
        else:
            commentary_parts.append("\nNo data quality issues detected. Dataset appears clean.")
        
        if completeness < 80:
            commentary_parts.append(f"\n⚠️  Data completeness is below 80% ({completeness:.1f}%). Consider investigating missing values.")
        elif completeness >= 95:
            commentary_parts.append(f"\n✓ Data completeness is excellent ({completeness:.1f}%).")
        
        if critical_issues or high_issues:
            commentary_parts.append(f"\nRecommendations:")
            commentary_parts.append("  • Review critical and high-priority issues first")
            commentary_parts.append("  • Address data quality issues before processing")
        
        return "\n".join(commentary_parts)

