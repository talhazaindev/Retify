"""Value Semantic Analyzer - analyzes data values to understand semantic meaning."""

import re
from typing import Any, Dict, List, Optional
import numpy as np
from app.core.logging import get_logger
from app.services.llm.embeddings import EmbeddingService

logger = get_logger(__name__)


class ValueSemanticAnalyzer:
    """
    Analyzes data values to understand semantic meaning.
    Understands that "$2" = "2.00" = "2 USD" semantically.
    """

    def __init__(self, llm_client=None):
        self.llm_client = llm_client
        try:
            self.embedding_service = EmbeddingService()
        except Exception as e:
            logger.warning('Failed to initialize embedding service', error=str(e))
            self.embedding_service = None

    def analyze_column_semantics(
        self,
        column_name: str,
        sample_values: List[Any],
        data_type: str
    ) -> Dict[str, Any]:
        """
        Analyze semantic meaning of a column based on its values.

        Returns:
            {
                "semantic_category": "monetary_value" | "identifier" | "text" | "date" | etc.,
                "detected_unit": "USD" | "PKR" | None,
                "value_patterns": ["$X", "X.XX", "X USD"],
                "normalized_values": [2.0, 5.0, 10.0],
                "confidence": 0.95
            }
        """
        # 1. Pattern detection (regex-based)
        patterns = self._detect_value_patterns(sample_values)

        # 2. Unit extraction
        units = self._extract_units(sample_values)

        # 3. Semantic category inference
        category = self._infer_semantic_category(column_name, patterns, units, data_type)

        # 4. LLM enhancement (if available)
        if self.llm_client:
            try:
                category = self._enhance_with_llm(column_name, sample_values, category)
            except Exception as e:
                logger.warning('LLM enhancement failed, using local category', error=str(e))

        return {
            "semantic_category": category,
            "detected_unit": units.get("primary"),
            "value_patterns": list(patterns),
            "normalized_values": self._normalize_values(sample_values, units),
            "confidence": self._calculate_confidence(patterns, units, category),
            "data_type": data_type
        }

    def compare_columns_semantically(
        self,
        col1_name: str, col1_values: List[Any],
        col2_name: str, col2_values: List[Any]
    ) -> float:
        """
        Compare two columns semantically based on values.

        Returns similarity score 0.0-1.0
        """
        # 1. Analyze each column
        col1_semantics = self.analyze_column_semantics(col1_name, col1_values, "auto")
        col2_semantics = self.analyze_column_semantics(col2_name, col2_values, "auto")

        # 2. Compare semantic categories
        category_match = 1.0 if col1_semantics["semantic_category"] == col2_semantics["semantic_category"] else 0.0

        # 3. Compare normalized values (if both are numeric)
        value_similarity = self._compare_normalized_values(
            col1_semantics["normalized_values"],
            col2_semantics["normalized_values"]
        )

        # 4. Compare units
        unit_match = 1.0 if col1_semantics["detected_unit"] == col2_semantics["detected_unit"] else 0.5

        # Combined score
        return (category_match * 0.4) + (value_similarity * 0.4) + (unit_match * 0.2)

    def _detect_value_patterns(self, values: List[Any]) -> List[str]:
        """Detect patterns like '$X', 'X USD', 'X.XX', etc."""
        patterns = set()
        for val in values[:100]:  # Sample first 100
            if val is None:
                continue
            val_str = str(val).strip()
            if not val_str:
                continue

            # Currency patterns
            if re.match(r'^\$[\d.,]+', val_str):
                patterns.add("currency_prefix_symbol")
            elif re.match(r'^[\d.,]+\s*[A-Z]{3}$', val_str):
                patterns.add("currency_suffix_code")
            elif re.match(r'^[A-Z]{3}\s*[\d.,]+', val_str, re.IGNORECASE):
                patterns.add("currency_prefix_code")
            elif re.match(r'^[\d.,]+$', val_str):
                patterns.add("numeric_only")
            elif re.match(r'^[\d.,]+\s*(dollars?|USD|PKR|EUR|AED|GBP)', val_str, re.IGNORECASE):
                patterns.add("currency_suffix_text")

            # Date patterns
            if re.match(r'^\d{4}-\d{2}-\d{2}', val_str):
                patterns.add("iso_date")
            elif re.match(r'^\d{4}/\d{2}/\d{2}', val_str):
                patterns.add("slash_date")
            elif re.match(r'^\d{2}-\d{2}-\d{4}', val_str):
                patterns.add("us_date")

            # Time patterns
            if re.search(r'\d{2}:\d{2}:\d{2}', val_str):
                patterns.add("time_format")

            # Percentage patterns
            if '%' in val_str or re.search(r'\d+\.?\d*\s*percent', val_str, re.IGNORECASE):
                patterns.add("percentage")

            # Boolean patterns
            if val_str.lower() in ['true', 'false', 'yes', 'no', '1', '0', 'y', 'n']:
                patterns.add("boolean_like")

        return list(patterns)

    def _extract_units(self, values: List[Any]) -> Dict[str, Any]:
        """Extract units from values (USD, $, PKR, EUR, etc.)"""
        units_found = {}
        for val in values[:100]:
            if val is None:
                continue
            val_str = str(val).strip()
            if not val_str:
                continue

            # Extract currency codes
            currency_match = re.search(r'\b(USD|PKR|EUR|AED|GBP|INR|CAD|AUD)\b', val_str, re.IGNORECASE)
            if currency_match:
                unit = currency_match.group(1).upper()
                units_found[unit] = units_found.get(unit, 0) + 1

            # Extract $ symbol
            if '$' in val_str:
                units_found['$'] = units_found.get('$', 0) + 1

            # Extract text units
            if re.search(r'\b(dollars?|rupees?|euros?|pounds?)\b', val_str, re.IGNORECASE):
                unit_text = re.search(r'\b(dollars?|rupees?|euros?|pounds?)\b', val_str, re.IGNORECASE).group(1).lower()
                if 'dollar' in unit_text:
                    units_found['USD'] = units_found.get('USD', 0) + 1
                elif 'rupee' in unit_text:
                    units_found['PKR'] = units_found.get('PKR', 0) + 1
                elif 'euro' in unit_text:
                    units_found['EUR'] = units_found.get('EUR', 0) + 1
                elif 'pound' in unit_text:
                    units_found['GBP'] = units_found.get('GBP', 0) + 1

        primary_unit = max(units_found.items(), key=lambda x: x[1])[0] if units_found else None
        return {"primary": primary_unit, "all": units_found}

    def _normalize_values(self, values: List[Any], units: Dict[str, Any]) -> List[float]:
        """Normalize values to numeric format (extract numbers, convert units)"""
        normalized = []
        for val in values:
            if val is None:
                normalized.append(None)
                continue

            # Extract numeric part
            val_str = str(val).strip()
            num_match = re.search(r'[\d.,]+', val_str)
            if num_match:
                num_str = num_match.group().replace(',', '')
                try:
                    num = float(num_str)
                    # Convert units if needed (basic conversion - should use UnitNormalizer for accurate rates)
                    if units.get("primary") == "PKR":
                        num = num / 278.0  # Approximate PKR to USD (should use actual rates)
                    elif units.get("primary") == "EUR":
                        num = num / 0.92  # Approximate EUR to USD
                    normalized.append(num)
                except (ValueError, TypeError):
                    normalized.append(None)
            else:
                normalized.append(None)

        return normalized

    def _compare_normalized_values(
        self,
        values1: List[float],
        values2: List[float]
    ) -> float:
        """Compare normalized values to determine similarity"""
        # Filter out None values
        v1 = [v for v in values1 if v is not None]
        v2 = [v for v in values2 if v is not None]

        if not v1 or not v2:
            return 0.0

        # Compare value ranges
        min1, max1 = min(v1), max(v1)
        min2, max2 = min(v2), max(v2)

        # Range overlap
        range_overlap = min(max1, max2) - max(min1, min2)
        range_union = max(max1, max2) - min(min1, min2)
        if range_union > 0:
            range_similarity = range_overlap / range_union
        else:
            range_similarity = 1.0 if min1 == min2 else 0.0

        # Value distribution similarity (using mean and std)
        mean1, mean2 = np.mean(v1), np.mean(v2)
        std1, std2 = np.std(v1) if len(v1) > 1 else 0, np.std(v2) if len(v2) > 1 else 0

        mean_similarity = 1.0 / (1.0 + abs(mean1 - mean2) / (max(abs(mean1), abs(mean2), 1)))
        std_similarity = 1.0 / (1.0 + abs(std1 - std2) / (max(std1, std2, 1)))

        return (range_similarity * 0.5) + (mean_similarity * 0.3) + (std_similarity * 0.2)

    def _infer_semantic_category(
        self,
        column_name: str,
        patterns: List[str],
        units: Dict[str, Any],
        data_type: str
    ) -> str:
        """Infer semantic category from column name, patterns, and units"""
        col_lower = column_name.lower()

        # Monetary value indicators
        if any(p in patterns for p in ["currency_prefix_symbol", "currency_suffix_code", "currency_prefix_code", "currency_suffix_text"]):
            return "monetary_value"
        if units.get("primary") in ["USD", "PKR", "EUR", "AED", "GBP", "$"]:
            return "monetary_value"
        if any(keyword in col_lower for keyword in ["price", "cost", "amount", "value", "fee", "charge", "total", "subtotal", "gross", "net"]):
            return "monetary_value"

        # Identifier indicators
        if any(keyword in col_lower for keyword in ["id", "code", "key", "uuid", "identifier", "sku", "barcode"]):
            return "identifier"

        # Date/time indicators
        if any(p in patterns for p in ["iso_date", "slash_date", "us_date", "time_format"]):
            return "date_time"
        if any(keyword in col_lower for keyword in ["date", "time", "timestamp", "created", "updated", "modified"]):
            return "date_time"

        # Location indicators
        if any(keyword in col_lower for keyword in ["city", "state", "region", "country", "location", "address", "zip", "postal"]):
            return "location"

        # Product indicators
        if any(keyword in col_lower for keyword in ["product", "item", "name", "title", "description", "brand", "category"]):
            return "product"

        # Quantity indicators
        if any(keyword in col_lower for keyword in ["quantity", "qty", "count", "amount", "number", "units"]):
            if "monetary_value" not in col_lower:  # Avoid conflict with price
                return "quantity"

        # Percentage indicators
        if "percentage" in patterns or "%" in column_name.lower():
            return "percentage"

        # Boolean indicators
        if "boolean_like" in patterns or any(keyword in col_lower for keyword in ["is_", "has_", "active", "enabled", "status"]):
            return "boolean"

        # Default to text
        return "text"

    def _enhance_with_llm(
        self,
        column_name: str,
        sample_values: List[Any],
        current_category: str
    ) -> str:
        """Enhance semantic category using LLM"""
        if not self.llm_client:
            return current_category

        try:
            sample_str = ', '.join([str(v) for v in sample_values[:20]])
            prompt = f"""Analyze the semantic meaning of this column:

Column Name: {column_name}
Sample Values: {sample_str}

Current Category: {current_category}

Determine the most appropriate semantic category from:
- monetary_value: Prices, costs, amounts, fees
- identifier: IDs, codes, SKUs, keys
- date_time: Dates, timestamps
- location: Cities, states, addresses
- product: Product names, descriptions, brands
- quantity: Counts, quantities, amounts (non-monetary)
- percentage: Percentages, ratios
- boolean: True/false, yes/no
- text: General text data

Respond with ONLY the category name (e.g., "monetary_value")."""

            response = self.llm_client.generate(prompt, temperature=0.2)
            category = response.strip().lower()

            # Validate category
            valid_categories = [
                "monetary_value", "identifier", "date_time", "location",
                "product", "quantity", "percentage", "boolean", "text"
            ]
            if category in valid_categories:
                return category

        except Exception as e:
            logger.warning('LLM category enhancement failed', error=str(e))

        return current_category

    def _calculate_confidence(
        self,
        patterns: List[str],
        units: Dict[str, Any],
        category: str
    ) -> float:
        """Calculate confidence score for semantic analysis"""
        confidence = 0.5  # Base confidence

        # Increase confidence if patterns detected
        if patterns:
            confidence += 0.2

        # Increase confidence if units detected
        if units.get("primary"):
            confidence += 0.2

        # Increase confidence for specific categories with strong indicators
        if category == "monetary_value" and units.get("primary"):
            confidence += 0.1
        elif category == "date_time" and any("date" in p or "time" in p for p in patterns):
            confidence += 0.1
        elif category == "identifier" and len(patterns) > 0:
            confidence += 0.1

        return min(1.0, confidence)

