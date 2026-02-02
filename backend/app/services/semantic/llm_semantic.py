"""LLM Semantic Analyzer - uses LLM to enhance semantic understanding."""

import json
import re
from typing import Any, Dict, List, Optional
from app.core.logging import get_logger
from app.services.llm.groq_client import GroqClient

logger = get_logger(__name__)


class LLMSemanticAnalyzer:
    """
    Uses LLM to understand semantic meaning of columns and values.
    """

    def __init__(self, llm_client: GroqClient):
        if not llm_client:
            raise ValueError("LLM client is required for LLMSemanticAnalyzer")
        self.llm_client = llm_client

    def analyze_semantic_domain(
        self,
        column_name: str,
        sample_values: List[str],
        other_columns: List[str] = None
    ) -> Dict[str, Any]:
        """
        Use LLM to analyze semantic domain of a column.

        Returns:
            {
                "domain": "price_domain",
                "semantic_meaning": "monetary value",
                "confidence": 0.95,
                "reasoning": "..."
            }
        """
        try:
            sample_str = ', '.join([str(v) for v in sample_values[:20]])
            other_cols_str = ', '.join(other_columns[:10]) if other_columns else "None"

            prompt = f"""Analyze the semantic meaning of this column:

Column Name: {column_name}
Sample Values: {sample_str}

Other columns in dataset: {other_cols_str}

Determine:
1. What semantic domain does this column belong to? (e.g., price_domain, product_domain, date_domain, identifier_domain, location_domain, quantity_domain, percentage_domain, boolean_domain, text_domain)
2. What is the semantic meaning? (e.g., "monetary value", "product identifier", "date/time", "location", "quantity", "percentage", "boolean", "text")
3. What units are present? (e.g., USD, PKR, EUR, $, or None)
4. Confidence level (0.0-1.0)

Respond in JSON format:
{{
    "domain": "price_domain",
    "semantic_meaning": "monetary value",
    "units": ["USD", "$"],
    "confidence": 0.95,
    "reasoning": "The column contains currency values with dollar signs and numeric amounts, indicating monetary values."
}}"""

            response = self.llm_client.generate(prompt, temperature=0.2)
            from app.services.llm.json_parser import parse_llm_json_response
            result = parse_llm_json_response(response, expected_keys=["domain"])

            if result:
                return {
                    "domain": result.get("domain", "text_domain"),
                    "semantic_meaning": result.get("semantic_meaning", "text"),
                    "units": result.get("units", []),
                    "confidence": float(result.get("confidence", 0.7)),
                    "reasoning": result.get("reasoning", "")
                }
        except Exception as e:
            logger.warning('LLM semantic domain analysis failed', column_name=column_name, error=str(e))

        return {"domain": "text_domain", "semantic_meaning": "text", "units": [], "confidence": 0.0, "reasoning": ""}

    def compare_columns_semantically(
        self,
        col1_name: str, col1_values: List[str],
        col2_name: str, col2_values: List[str]
    ) -> Dict[str, Any]:
        """Use LLM to compare two columns semantically"""
        try:
            col1_sample = ', '.join([str(v) for v in col1_values[:20]])
            col2_sample = ', '.join([str(v) for v in col2_values[:20]])

            prompt = f"""Compare these two columns semantically:

Column 1: {col1_name}
Values: {col1_sample}

Column 2: {col2_name}
Values: {col2_sample}

Are these columns semantically equivalent? Do they represent the same concept?
Consider:
- Field names
- Value formats
- Units
- Semantic meaning

Respond in JSON:
{{
    "semantically_equivalent": true,
    "similarity_score": 0.95,
    "reasoning": "Both columns represent monetary values in USD, with similar value ranges.",
    "suggested_domain": "price_domain"
}}"""

            response = self.llm_client.generate(prompt, temperature=0.2)
            from app.services.llm.json_parser import parse_llm_json_response
            result = parse_llm_json_response(response, expected_keys=["semantically_equivalent"])

            if result:
                return {
                    "semantically_equivalent": bool(result.get("semantically_equivalent", False)),
                    "similarity_score": float(result.get("similarity_score", 0.0)),
                    "reasoning": result.get("reasoning", ""),
                    "suggested_domain": result.get("suggested_domain", "")
                }
        except Exception as e:
            logger.warning('LLM column comparison failed', col1=col1_name, col2=col2_name, error=str(e))

        return {
            "semantically_equivalent": False,
            "similarity_score": 0.0,
            "reasoning": "",
            "suggested_domain": ""
        }

    def enhance_domain_assignment(
        self,
        domain_name: str,
        columns: List[Dict[str, Any]],
        current_confidence: float
    ) -> Dict[str, Any]:
        """
        Use LLM to validate and enhance domain assignment.

        Args:
            domain_name: Current domain name
            columns: List of column info dicts with name, values, etc.
            current_confidence: Current confidence score

        Returns:
            Enhanced domain info with updated confidence and suggestions
        """
        try:
            columns_info = []
            for col in columns[:5]:  # Sample first 5 columns
                col_str = f"Name: {col.get('name', '')}, Values: {', '.join([str(v) for v in col.get('values', [])[:10]])}"
                columns_info.append(col_str)

            prompt = f"""Validate this semantic domain assignment:

Domain Name: {domain_name}
Current Confidence: {current_confidence}

Columns in this domain:
{chr(10).join(columns_info)}

Is this domain assignment correct? Should any columns be moved to different domains?
Provide:
1. Validation (correct/incorrect/partial)
2. Updated confidence (0.0-1.0)
3. Suggestions for improvement

Respond in JSON:
{{
    "validation": "correct",
    "confidence": 0.95,
    "suggestions": "All columns correctly represent monetary values.",
    "columns_to_move": []
}}"""

            response = self.llm_client.generate(prompt, temperature=0.2)
            from app.services.llm.json_parser import parse_llm_json_response
            result = parse_llm_json_response(response, expected_keys=["validation"])

            if result:
                return {
                    "validation": result.get("validation", "unknown"),
                    "confidence": float(result.get("confidence", current_confidence)),
                    "suggestions": result.get("suggestions", ""),
                    "columns_to_move": result.get("columns_to_move", [])
                }
        except Exception as e:
            logger.warning('LLM domain validation failed', domain_name=domain_name, error=str(e))

        return {
            "validation": "unknown",
            "confidence": current_confidence,
            "suggestions": "",
            "columns_to_move": []
        }

    def suggest_master_field_name(
        self,
        domain_name: str,
        semantic_meaning: str,
        column_names: List[str]
    ) -> str:
        """
        Use LLM to suggest a canonical master field name for a domain.

        Args:
            domain_name: Domain name (e.g., "price_domain")
            semantic_meaning: Semantic meaning (e.g., "monetary value")
            column_names: List of column names in this domain

        Returns:
            Suggested master field name
        """
        try:
            col_names_str = ', '.join(column_names[:10])

            prompt = f"""Suggest a canonical master field name for this semantic domain:

Domain: {domain_name}
Semantic Meaning: {semantic_meaning}
Column Names: {col_names_str}

Suggest a clean, descriptive, canonical field name that represents this domain.
Examples:
- price_domain → "price"
- product_domain → "product_name"
- date_domain → "date"
- location_domain → "location"

Respond with ONLY the field name (e.g., "price"), no explanation."""

            response = self.llm_client.generate(prompt, temperature=0.1)
            master_field = response.strip().lower().replace(' ', '_').replace('-', '_')

            # Clean up the response (remove quotes, JSON formatting, etc.)
            master_field = re.sub(r'["\'{}]', '', master_field)
            master_field = master_field.split('\n')[0].strip()

            if master_field:
                return master_field
        except Exception as e:
            logger.warning('LLM master field suggestion failed', domain_name=domain_name, error=str(e))

        # Fallback: use domain name without "_domain" suffix
        return domain_name.replace("_domain", "")

