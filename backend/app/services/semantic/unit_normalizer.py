"""Unit Normalizer - extracts, normalizes, and converts units systematically."""

import re
from typing import Optional, Tuple
from app.core.logging import get_logger

logger = get_logger(__name__)


class UnitNormalizer:
    """
    Extracts units from values and normalizes to standard format.
    Handles currency conversions (USD ↔ PKR ↔ EUR).
    """

    # Currency conversion rates (should be configurable/API-based)
    # Rates are relative to USD (1.0)
    CURRENCY_RATES = {
        "USD": 1.0,
        "PKR": 0.0036,  # 1 PKR = 0.0036 USD (approximate, should use live rates)
        "EUR": 1.08,    # 1 EUR = 1.08 USD (approximate)
        "AED": 0.27,    # 1 AED = 0.27 USD (approximate)
        "GBP": 1.27,    # 1 GBP = 1.27 USD (approximate)
        "INR": 0.012,   # 1 INR = 0.012 USD (approximate)
        "CAD": 0.74,    # 1 CAD = 0.74 USD (approximate)
        "AUD": 0.67,    # 1 AUD = 0.67 USD (approximate)
    }

    # Symbol to currency mapping
    SYMBOL_TO_CURRENCY = {
        "$": "USD",
        "€": "EUR",
        "£": "GBP",
        "₹": "INR",
        "A$": "AUD",
        "C$": "CAD",
    }

    def normalize_value(
        self,
        value: str,
        target_unit: str = "USD",
        source_unit: Optional[str] = None
    ) -> Tuple[Optional[float], Optional[str]]:
        """
        Normalize value to standard format.

        Returns: (normalized_numeric_value, normalized_unit)
        """
        # 1. Extract numeric value
        numeric_value = self._extract_numeric(value)
        if numeric_value is None:
            return (None, None)

        # 2. Detect source unit if not provided
        if source_unit is None:
            source_unit = self._detect_unit(value)

        # 3. Convert to target unit
        if source_unit and source_unit in self.CURRENCY_RATES:
            if source_unit != target_unit:
                conversion_rate = self.CURRENCY_RATES[target_unit] / self.CURRENCY_RATES[source_unit]
                numeric_value = numeric_value * conversion_rate
                logger.debug(
                    'Currency conversion',
                    source_unit=source_unit,
                    target_unit=target_unit,
                    rate=conversion_rate,
                    original_value=value,
                    converted_value=numeric_value
                )
        elif source_unit == "$":
            # $ symbol defaults to USD
            source_unit = "USD"
        elif source_unit and source_unit not in self.CURRENCY_RATES:
            # Unknown unit, assume target unit
            logger.warning('Unknown unit, assuming target unit', source_unit=source_unit, target_unit=target_unit)
            source_unit = target_unit

        return (numeric_value, target_unit)

    def _extract_numeric(self, value: str) -> Optional[float]:
        """Extract numeric value from string like '$2', '2 USD', '2.00'"""
        if value is None:
            return None

        # Convert to string
        value_str = str(value).strip()
        if not value_str:
            return None

        # Remove currency symbols and codes
        cleaned = re.sub(r'\b(USD|PKR|EUR|AED|GBP|INR|CAD|AUD)\b', '', value_str, flags=re.IGNORECASE)
        cleaned = cleaned.replace('$', '').replace('€', '').replace('£', '').replace('₹', '')
        cleaned = cleaned.replace(',', '').strip()

        # Remove common text words
        cleaned = re.sub(r'\b(dollars?|rupees?|euros?|pounds?|cents?)\b', '', cleaned, flags=re.IGNORECASE)
        cleaned = cleaned.strip()

        try:
            return float(cleaned)
        except (ValueError, TypeError):
            # Try to extract just the numeric part
            num_match = re.search(r'[\d.,]+', cleaned)
            if num_match:
                num_str = num_match.group().replace(',', '')
                try:
                    return float(num_str)
                except (ValueError, TypeError):
                    pass
            return None

    def _detect_unit(self, value: str) -> Optional[str]:
        """Detect unit from value string"""
        if value is None:
            return None

        value_str = str(value).upper()

        # Check for currency codes
        for currency in self.CURRENCY_RATES.keys():
            if currency in value_str:
                return currency

        # Check for currency symbols
        for symbol, currency in self.SYMBOL_TO_CURRENCY.items():
            if symbol in value_str:
                return currency

        # Check for text-based currency indicators
        if re.search(r'\b(USD|DOLLAR)', value_str):
            return "USD"
        elif re.search(r'\b(PKR|RUPEE)', value_str):
            return "PKR"
        elif re.search(r'\b(EUR|EURO)', value_str):
            return "EUR"
        elif re.search(r'\b(GBP|POUND)', value_str):
            return "GBP"
        elif re.search(r'\b(AED|DIRHAM)', value_str):
            return "AED"

        # Default: if $ symbol present, assume USD
        if '$' in value_str:
            return "USD"

        return None

    def get_conversion_rate(self, from_unit: str, to_unit: str) -> float:
        """Get conversion rate between two units"""
        if from_unit not in self.CURRENCY_RATES or to_unit not in self.CURRENCY_RATES:
            return 1.0

        if from_unit == to_unit:
            return 1.0

        return self.CURRENCY_RATES[to_unit] / self.CURRENCY_RATES[from_unit]

    def normalize_to_standard_format(
        self,
        value: str,
        target_unit: str = "USD"
    ) -> str:
        """
        Normalize value to standard string format.

        Example: "$2" → "2.00 USD"
        """
        numeric_value, unit = self.normalize_value(value, target_unit)
        if numeric_value is None:
            return str(value)

        return f"{numeric_value:.2f} {unit}"

