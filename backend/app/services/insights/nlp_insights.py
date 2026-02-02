from typing import Any, Dict, List
from app.core.exceptions import SQLGenerationError
from app.core.logging import get_logger
from app.models.insights import InsightRequest, InsightResponse, SQLQuery
from app.services.llm.groq_client import GroqClient
from app.services.warehouse.duckdb_store import DuckDBWarehouse
logger = get_logger(__name__)

class NLPInsightsService:

    def __init__(self):
        try:
            self.llm_client = GroqClient()
            logger.info('LLM client initialized successfully for insights service')
        except (ValueError, Exception) as e:
            logger.warning('LLM client not available for insights service, will use local fallbacks', error=str(e))
            self.llm_client = None
        self.warehouse = DuckDBWarehouse()

    def generate_insight(self, request: InsightRequest) -> InsightResponse:
        if not self.llm_client:
            from fastapi import HTTPException, status
            logger.error('Insights service requires LLM client but GROQ_API_KEY is not set', question=request.question)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail='Insights functionality requires GROQ_API_KEY to be set in environment variables. Please configure your API key to use insights features.'
            )
        try:
            schema_info = self.warehouse.get_schema_info()
            logger.info('Generating SQL', question=request.question)
            sql_result = self.llm_client.generate_sql(request.question, schema_info)
            sql_query = SQLQuery(query=sql_result.get('query', ''), confidence=sql_result.get('confidence', 0.0), explanation=sql_result.get('explanation', ''))
            try:
                import threading
                import queue
                query_timeout = 30
                max_results = 1000
                result_queue = queue.Queue()
                exception_queue = queue.Queue()

                def execute_query():
                    try:
                        result = self.warehouse.query(sql_query.query)
                        result_queue.put(result)
                    except Exception as e:
                        exception_queue.put(e)
                query_thread = threading.Thread(target=execute_query)
                query_thread.daemon = True
                query_thread.start()
                query_thread.join(timeout=query_timeout)
                if query_thread.is_alive():
                    logger.error('Query timeout', sql=sql_query.query[:100])
                    raise SQLGenerationError(f'Query execution exceeded {query_timeout} seconds timeout')
                if not exception_queue.empty():
                    exception = exception_queue.get()
                    raise exception
                if result_queue.empty():
                    raise SQLGenerationError('Query execution returned no results')
                results = result_queue.get()
                if len(results) > max_results:
                    logger.warning('Result size exceeds limit, truncating', total_results=len(results), max_results=max_results)
                    results = results[:max_results]
            except SQLGenerationError:
                raise
            except Exception as e:
                logger.error('SQL execution failed', error=str(e), sql=sql_query.query)
                raise SQLGenerationError(f'SQL execution failed: {str(e)}') from e
            narration = self.llm_client.narrate_insights(sql_query.query, results)
            visualization_suggestions = self._suggest_visualizations(sql_query.query, results)
            return InsightResponse(question=request.question, sql_query=sql_query, results=results, narration=narration, visualization_suggestions=visualization_suggestions)
        except Exception as e:
            logger.error('Insight generation failed', error=str(e))
            raise SQLGenerationError(f'Insight generation failed: {str(e)}') from e

    def _suggest_visualizations(self, sql: str, results: List[Dict[str, Any]]) -> List[str]:
        suggestions = []
        if not results:
            return suggestions
        sql_lower = sql.lower()
        result_keys = list(results[0].keys()) if results else []
        if any((key in sql_lower for key in ['date', 'time', 'timestamp', 'month', 'year'])):
            suggestions.append('line_chart')
        if any((keyword in sql_lower for keyword in ['sum', 'count', 'avg', 'max', 'min', 'group by'])):
            if len(result_keys) == 2:
                suggestions.append('bar_chart')
            elif len(result_keys) > 2:
                suggestions.append('table')
        if any((keyword in sql_lower for keyword in ['compare', 'vs', 'versus', 'between'])):
            suggestions.append('comparison_chart')
        if any((key in result_keys for key in ['city', 'region', 'store_name', 'location'])):
            suggestions.append('map')
        return suggestions[:3]