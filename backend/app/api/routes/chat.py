from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from app.core.logging import get_logger
from app.database.connection import get_session
from app.models.chat import ChatMessage, ChatRequest, ChatResponse, Conversation, ConversationHistory, ContextInfo
from app.models.job import Job
from app.services.chat.chat_service import ChatService
from app.services.chat.context_retriever import ContextRetriever
from app.services.warehouse.duckdb_store import DuckDBWarehouse
logger = get_logger(__name__)
router = APIRouter(prefix='/api/chat', tags=['chat'])
chat_service = ChatService()
context_retriever = ContextRetriever()
warehouse = DuckDBWarehouse()

@router.post('/message', response_model=ChatResponse)
def send_message(request: ChatRequest, session: Session=Depends(get_session)):
    try:
        job = session.get(Job, request.job_id)
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f'Job {request.job_id} not found')
        response = chat_service.process_message(request, session, request.conversation_id)
        return response
    except HTTPException:
        raise
    except Exception as e:
        logger.error('Error processing chat message', error=str(e), job_id=request.job_id, exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Failed to process message: {str(e)}')

@router.get('/history/{job_id}', response_model=ConversationHistory)
def get_conversation_history(job_id: int, session: Session=Depends(get_session)):
    try:
        job = session.get(Job, job_id)
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f'Job {job_id} not found')
        statement = select(Conversation).where(Conversation.job_id == job_id).limit(1)
        conversation = session.exec(statement).first()
        if not conversation:
            return ConversationHistory(conversation_id=0, job_id=job_id, messages=[], created_at=job.created_at, updated_at=job.updated_at)
        statement = select(ChatMessage).where(ChatMessage.conversation_id == conversation.id).order_by(ChatMessage.created_at)
        messages = session.exec(statement).all()
        formatted_messages = []
        for msg in messages:
            formatted_messages.append({'id': msg.id, 'role': msg.role, 'content': msg.content, 'sources': msg.sources, 'created_at': msg.created_at.isoformat() if msg.created_at else None})
        return ConversationHistory(conversation_id=conversation.id, job_id=job_id, messages=formatted_messages, created_at=conversation.created_at, updated_at=conversation.updated_at)
    except HTTPException:
        raise
    except Exception as e:
        logger.error('Error getting conversation history', error=str(e), job_id=job_id, exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Failed to get conversation history: {str(e)}')

@router.delete('/history/{job_id}', status_code=status.HTTP_204_NO_CONTENT)
def clear_conversation_history(job_id: int, session: Session=Depends(get_session)):
    try:
        job = session.get(Job, job_id)
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f'Job {job_id} not found')
        statement = select(Conversation).where(Conversation.job_id == job_id)
        conversations = session.exec(statement).all()
        for conversation in conversations:
            statement = select(ChatMessage).where(ChatMessage.conversation_id == conversation.id)
            messages = session.exec(statement).all()
            for msg in messages:
                session.delete(msg)
            session.delete(conversation)
        session.commit()
        logger.info('Conversation history cleared', job_id=job_id)
    except HTTPException:
        raise
    except Exception as e:
        logger.error('Error clearing conversation history', error=str(e), job_id=job_id, exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Failed to clear conversation history: {str(e)}')

@router.get('/context/{job_id}', response_model=ContextInfo)
def get_context_info(job_id: int, session: Session=Depends(get_session)):
    try:
        job = session.get(Job, job_id)
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f'Job {job_id} not found')
        context = context_retriever.get_context(job_id, session)
        schema_fields = []
        if context.get('schema', {}).get('fields'):
            for field in context['schema']['fields']:
                canonical = field.get('canonical_field') or field.get('source_field', 'unknown')
                schema_fields.append(canonical)
        warehouse_tables = list(context.get('warehouse_schema', {}).keys())
        return ContextInfo(job_id=job_id, has_schema=bool(context.get('schema', {}).get('fields')), has_issues=bool(context.get('issues')), has_stats=bool(context.get('stats')), has_warehouse=bool(context.get('warehouse_schema')), schema_fields=schema_fields, warehouse_tables=warehouse_tables, total_issues=len(context.get('issues', [])))
    except HTTPException:
        raise
    except Exception as e:
        logger.error('Error getting context info', error=str(e), job_id=job_id, exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Failed to get context info: {str(e)}')