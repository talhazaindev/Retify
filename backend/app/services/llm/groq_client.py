import time
from typing import Any, Dict, List, Optional
from groq import Groq
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from app.core.config import get_settings
from app.core.exceptions import SchemaDetectionError
from app.core.logging import get_logger

class RateLimitError(Exception):
    pass
settings = get_settings()
logger = get_logger(__name__)

class GroqClient:

    def __init__(self):
        if not settings.GROQ_API_KEY:
            raise ValueError('GROQ_API_KEY not set in environment')
        self.client = Groq(api_key=settings.GROQ_API_KEY)
        self.model = settings.GROQ_MODEL

    @retry(stop=stop_after_attempt(5), wait=wait_exponential(multiplier=2, min=4, max=30), retry=retry_if_exception_type((RateLimitError, Exception)))
    def generate(self, prompt: str, system_prompt: Optional[str]=None, temperature: float=0.3) -> str:
        from app.services.llm.rate_limiter import RateLimiter
        rate_limiter = RateLimiter()
        rate_limiter.wait_if_needed()
        try:
            messages = []
            if system_prompt:
                messages.append({'role': 'system', 'content': system_prompt})
            messages.append({'role': 'user', 'content': prompt})
            response = self.client.chat.completions.create(model=self.model, messages=messages, temperature=temperature, timeout=30.0)
            return response.choices[0].message.content
        except Exception as e:
            error_str = str(e).lower()
            error_type = type(e).__name__
            is_rate_limit = isinstance(e, RateLimitError) or '429' in error_str or 'rate limit' in error_str or ('too many requests' in error_str) or (error_type == 'RateLimitError')
            if is_rate_limit:
                logger.warning('Rate limit hit, will retry with backoff', error=str(e), error_type=error_type, retry_after=getattr(e, 'retry_after', None))
                if hasattr(e, 'retry_after') and e.retry_after:
                    wait_time = float(e.retry_after) + 1
                    logger.info('Waiting for rate limit', wait_seconds=wait_time)
                    time.sleep(wait_time)
                rate_limiter.handle_rate_limit_error()
                raise RateLimitError(f'Rate limit exceeded: {str(e)}') from e
            logger.error('Groq API error', error=str(e), error_type=type(e).__name__)
            raise SchemaDetectionError(f'LLM generation failed: {str(e)}') from e

    def detect_schema(self, sample_data: List[Dict[str, Any]], file_type: str) -> Dict[str, Any]:
        from app.services.llm.schema_cache import SchemaCache
        cached_schema = SchemaCache.get(sample_data, file_type)
        if cached_schema:
            logger.info('Using cached schema detection')
            return cached_schema
        system_prompt = 'You are a data schema detection expert. Analyze ANY dataset and identify:\n1. Field names and their semantic meaning - suggest clean, descriptive canonical field names\n2. Data types (string, integer, float, date, boolean)\n3. Units (currency, weight, volume, count, percentage, etc.) if applicable\n4. Confidence scores (0.0 to 1.0)\n\nIMPORTANT: Do NOT assume specific field names. Analyze the actual data and suggest appropriate canonical names based on the content and context. The dataset can be from ANY domain (retail, healthcare, finance, etc.).\n\nReturn a JSON object with this structure:\n{\n  "fields": [\n    {\n      "source_field": "original_name",\n      "canonical_field": "clean_descriptive_name",\n      "data_type": "string|integer|float|date|boolean",\n      "confidence": 0.95,\n      "unit": "USD|kg|ml|count|percentage|null",\n      "description": "field description"\n    }\n  ],\n  "overall_confidence": 0.9\n}'
        sample_str = '\n'.join([str(row) for row in sample_data[:10]])
        user_prompt = f'Analyze this data sample and detect the schema:\n\nFile type: {file_type}\nSample data:\n{sample_str}\n\nProvide the schema detection JSON.'
        try:
            response = self.generate(user_prompt, system_prompt=system_prompt)
            from app.services.llm.json_parser import parse_llm_json_response
            schema_data = parse_llm_json_response(response, expected_keys=['fields'])
            if not schema_data:
                raise SchemaDetectionError('Failed to parse schema from LLM response')
            SchemaCache.set(sample_data, file_type, schema_data)
            logger.info('Schema detected', fields=len(schema_data.get('fields', [])))
            return schema_data
        except Exception as e:
            logger.error('Schema detection failed', error=str(e))
            raise SchemaDetectionError(f'Schema detection failed: {str(e)}') from e

    def generate_sql(self, question: str, schema_info: Dict[str, Any]) -> Dict[str, Any]:
        system_prompt = 'You are a SQL generation expert. Generate valid SQL queries for data analysis.\nThe database uses DuckDB syntax. \n\nIMPORTANT: Use ONLY the tables and columns provided in the schema_info. Do NOT assume any specific table or column names. The schema_info contains the actual database structure.\n\nReturn JSON:\n{\n  "query": "SELECT ...",\n  "explanation": "This query...",\n  "confidence": 0.95\n}'
        user_prompt = f'Generate a SQL query for this question: {question}\n\nSchema info: {schema_info}'
        try:
            response = self.generate(user_prompt, system_prompt=system_prompt, temperature=0.2)
            from app.services.llm.json_parser import parse_llm_json_response
            sql_data = parse_llm_json_response(response, expected_keys=['query'])
            if not sql_data:
                raise SchemaDetectionError('Failed to parse SQL from LLM response')
            return sql_data
        except Exception as e:
            logger.error('SQL generation failed', error=str(e))
            raise SchemaDetectionError(f'SQL generation failed: {str(e)}') from e

    def narrate_insights(self, query: str, results: List[Dict[str, Any]]) -> str:
        system_prompt = 'You are a data analyst. Provide clear, concise insights from data results.\nFocus on key findings, trends, and actionable insights.'
        results_str = str(results[:20])
        user_prompt = f'Query: {query}\n\nResults:\n{results_str}\n\nProvide a clear, concise insight narration.'
        try:
            narration = self.generate(user_prompt, system_prompt=system_prompt)
            return narration
        except Exception as e:
            logger.error('Insight narration failed', error=str(e))
            return f'Analysis of {len(results)} records.'