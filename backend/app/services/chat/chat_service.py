from typing import Any, Dict, List, Optional
from sqlmodel import Session, select
from app.core.logging import get_logger
from app.models.chat import ChatMessage, ChatRequest, ChatResponse, Conversation, SourceReference
from app.services.chat.context_retriever import ContextRetriever
from app.services.llm.groq_client import GroqClient
logger = get_logger(__name__)

class ChatService:

    def __init__(self):
        try:
            self.llm_client = GroqClient()
            logger.info('LLM client initialized successfully for chat service')
        except (ValueError, Exception) as e:
            logger.warning('LLM client not available for chat service, will use local fallbacks', error=str(e))
            self.llm_client = None
        self.context_retriever = ContextRetriever()

    def process_message(self, request: ChatRequest, session: Session, conversation_id: Optional[int]=None) -> ChatResponse:
        if not self.llm_client:
            from fastapi import HTTPException, status
            logger.error('Chat service requires LLM client but GROQ_API_KEY is not set', job_id=request.job_id)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail='Chat functionality requires GROQ_API_KEY to be set in environment variables. Please configure your API key to use chat features.'
            )
        try:
            if conversation_id:
                conversation = session.get(Conversation, conversation_id)
                if not conversation or conversation.job_id != request.job_id:
                    logger.warning('Conversation not found or job mismatch', conversation_id=conversation_id, job_id=request.job_id)
                    conversation_id = None
            if not conversation_id:
                conversation = Conversation(job_id=request.job_id)
                session.add(conversation)
                session.commit()
                session.refresh(conversation)
                conversation_id = conversation.id
            context = self.context_retriever.get_context(request.job_id, session)
            formatted_context = self.context_retriever.format_context_for_prompt(context)
            history_messages = self._get_conversation_history(conversation_id, session, limit=5)
            conversation_context = self._format_conversation_history(history_messages)
            system_prompt = self._get_system_prompt()
            user_prompt = self._format_user_prompt(request.message, formatted_context, conversation_context)
            logger.info('Generating chat response', job_id=request.job_id, conversation_id=conversation_id)
            response_text = self.llm_client.generate(prompt=user_prompt, system_prompt=system_prompt, temperature=0.7)
            sources = self._extract_sources(context)
            user_message = ChatMessage(conversation_id=conversation_id, role='user', content=request.message, sources={})
            session.add(user_message)
            assistant_message = ChatMessage(conversation_id=conversation_id, role='assistant', content=response_text, sources={'sources': [s.dict() for s in sources]})
            session.add(assistant_message)
            from datetime import datetime
            conversation.updated_at = datetime.utcnow()
            session.commit()
            session.refresh(assistant_message)
            logger.info('Chat response generated', job_id=request.job_id, conversation_id=conversation_id, message_id=assistant_message.id, response_length=len(response_text))
            return ChatResponse(message=response_text, sources=sources, conversation_id=conversation_id, confidence=0.85, message_id=assistant_message.id)
        except Exception as e:
            logger.error('Error processing chat message', error=str(e), job_id=request.job_id, exc_info=True)
            raise

    def _get_system_prompt(self) -> str:
        return "You are a helpful and knowledgeable data assistant for a retail data unification platform called Retify.\n\nYour role is to help users understand their data, answer questions about:\n- Dataset schema and structure\n- Data quality issues and how to fix them\n- Processing statistics and results\n- Specific data values and queries\n- Best practices for data management\n\nGuidelines:\n1. Be concise but thorough\n2. Use the provided context to give accurate answers\n3. If you reference data, cite the source\n4. If a question requires querying data, suggest the SQL query\n5. Be friendly and professional\n6. If you don't know something, say so rather than guessing\n\nAlways base your answers on the context provided. If the context doesn't contain the information needed, let the user know."

    def _format_user_prompt(self, message: str, context: str, conversation_history: str) -> str:
        prompt_parts = []
        if conversation_history:
            prompt_parts.append('## Previous Conversation')
            prompt_parts.append(conversation_history)
            prompt_parts.append('')
        prompt_parts.append('## Current Context')
        prompt_parts.append(context)
        prompt_parts.append('')
        prompt_parts.append('## User Question')
        prompt_parts.append(message)
        prompt_parts.append('')
        prompt_parts.append('Please provide a helpful answer based on the context above.')
        return '\n'.join(prompt_parts)

    def _get_conversation_history(self, conversation_id: int, session: Session, limit: int=5) -> List[ChatMessage]:
        try:
            statement = select(ChatMessage).where(ChatMessage.conversation_id == conversation_id).order_by(ChatMessage.created_at.desc()).limit(limit)
            messages = session.exec(statement).all()
            return list(reversed(messages))
        except Exception as e:
            logger.warning('Error getting conversation history', error=str(e), conversation_id=conversation_id)
            return []

    def _format_conversation_history(self, messages: List[ChatMessage]) -> str:
        if not messages:
            return ''
        parts = []
        for msg in messages:
            role_label = 'User' if msg.role == 'user' else 'Assistant'
            parts.append(f'{role_label}: {msg.content}')
        return '\n'.join(parts)

    def _extract_sources(self, context: Dict[str, Any]) -> List[SourceReference]:
        sources = []
        if context.get('schema', {}).get('fields'):
            sources.append(SourceReference(type='schema', reference=f"job_{context.get('job_id')}_schema", description='Dataset schema information', metadata={'field_count': context['schema'].get('field_count', 0)}))
        if context.get('issues'):
            sources.append(SourceReference(type='metadata', reference=f"job_{context.get('job_id')}_issues", description='Data quality issues', metadata={'total_issues': len(context['issues'])}))
        if context.get('stats'):
            sources.append(SourceReference(type='metadata', reference=f"job_{context.get('job_id')}_stats", description='Processing statistics', metadata={}))
        if context.get('warehouse_schema'):
            tables = list(context['warehouse_schema'].keys())
            sources.append(SourceReference(type='warehouse', reference=f'warehouse_tables', description=f'Data warehouse ({len(tables)} tables)', metadata={'tables': tables[:5]}))
        if context.get('sample_data', {}).get('table'):
            sample = context['sample_data']
            sources.append(SourceReference(type='warehouse', reference=f"table_{sample.get('table')}", description=f"Sample data from {sample.get('table')}", metadata={'row_count': sample.get('row_count', 0)}))
        return sources