import json
import re
from typing import Any, Dict, Optional
from app.core.logging import get_logger
logger = get_logger(__name__)

def parse_llm_json_response(response: str, expected_keys: Optional[list]=None) -> Optional[Dict[str, Any]]:
    if not response or not isinstance(response, str):
        return None
    json_block_match = re.search('```(?:json|python)?\\s*(\\{.*?\\})\\s*```', response, re.DOTALL)
    if json_block_match:
        try:
            json_str = json_block_match.group(1)
            json_start = json_str.find('{')
            json_end = json_str.rfind('}')
            if json_start >= 0 and json_end > json_start:
                json_str = json_str[json_start:json_end + 1]
            result = json.loads(json_str)
            if _validate_json_structure(result, expected_keys):
                return result
        except json.JSONDecodeError as e:
            logger.debug('Failed to parse JSON from code block', error=str(e))
    brace_count = 0
    start_idx = -1
    for i, char in enumerate(response):
        if char == '{':
            if brace_count == 0:
                start_idx = i
            brace_count += 1
        elif char == '}':
            brace_count -= 1
            if brace_count == 0 and start_idx >= 0:
                json_str = response[start_idx:i + 1]
                try:
                    result = json.loads(json_str)
                    if _validate_json_structure(result, expected_keys):
                        return result
                except json.JSONDecodeError:
                    pass
                start_idx = -1
    json_match = re.search('\\{[^{}]*(?:\\{[^{}]*\\}[^{}]*)*\\}', response, re.DOTALL)
    if json_match:
        try:
            result = json.loads(json_match.group(0))
            if _validate_json_structure(result, expected_keys):
                return result
        except json.JSONDecodeError:
            pass
    try:
        result = json.loads(response.strip())
        if isinstance(result, dict) and _validate_json_structure(result, expected_keys):
            return result
    except json.JSONDecodeError:
        pass
    logger.warning('Failed to parse JSON from LLM response', response_preview=response[:200] if len(response) > 200 else response)
    return None

def _validate_json_structure(data: Dict[str, Any], expected_keys: Optional[list]=None) -> bool:
    if not isinstance(data, dict):
        return False
    if expected_keys:
        return any((key in data for key in expected_keys))
    return True

def extract_list_from_json(data: Dict[str, Any], key: str, fallback_key: Optional[str]=None) -> list:
    if key in data and isinstance(data[key], list):
        return data[key]
    if fallback_key and fallback_key in data and isinstance(data[fallback_key], list):
        return data[fallback_key]
    for k in data.keys():
        if k.lower() == key.lower() and isinstance(data[k], list):
            return data[k]
    return []