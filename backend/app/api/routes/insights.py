from fastapi import APIRouter, HTTPException, status
from app.core.logging import get_logger
from app.models.insights import InsightRequest, InsightResponse
from app.services.insights.nlp_insights import NLPInsightsService
logger = get_logger(__name__)
router = APIRouter(prefix='/api/insights', tags=['insights'])
insights_service = NLPInsightsService()

@router.post('', response_model=InsightResponse)
def generate_insight(request: InsightRequest):
    try:
        return insights_service.generate_insight(request)
    except Exception as e:
        logger.error('Insight generation failed', error=str(e))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Insight generation failed: {str(e)}')