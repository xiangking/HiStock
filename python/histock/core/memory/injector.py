"""
Core memory injection utility.
"""
from typing import List, Optional
import json
from loguru import logger
from agno.models.message import Message
from histock.core.conversation.manager import ConversationManager
from histock.core.types import Role

async def get_full_history_as_messages(
    conversation_id: str, 
    manager: ConversationManager,
    exclude_last_n: int = 0
) -> List[Message]:
    """
    Fetch all conversation items from the Manager and convert to Agno Messages.
    
    Args:
        conversation_id: The ID of the conversation to fetch history for.
        manager: The ConversationManager instance to use for data retrieval.
        exclude_last_n: Number of most recent items to exclude (useful if query is already processed).
        
    Returns:
        List[Message]: A list of Agno Message objects ready for context injection.
    """
    try:
        # 1. Fetch all items (sorted by time)
        # Limit is None implies fetching all history. 
        # CAUTION: In production with huge history, this might need pagination or summarization.
        items = await manager.get_items(conversation_id=conversation_id)
        
        if not items:
            return []
            
        # Apply exclusion if needed
        if exclude_last_n > 0:
            items = items[:-exclude_last_n]
            
        messages = []
        for item in items:
            # Map Role: Agno uses 'user'/'assistant'/'system' typically.
            # Histock uses Role.USER ('user'), Role.AGENT ('agent'), Role.SYSTEM ('system').
            if item.role == Role.USER:
                role = "user"
            elif item.role == Role.AGENT:
                role = "assistant"
            elif item.role == Role.SYSTEM:
                role = "system"
            else:
                role = "user" # Fallback
            
            # Content logic: Handle payload which might be JSON string or plain string
            content = item.payload
            
            # If payload is JSON-serialized dict (which it often is in HiStock), 
            # we might want to extract the 'content' field if it's a structured message,
            # or just pass the raw payload string if the LLM can handle it.
            # For now, let's try to be smart: if it looks like a JSON wrapper {"content": "..."} we unwrap it.
            try:
                if content and content.strip().startswith("{") and content.strip().endswith("}"):
                    data = json.loads(content)
                    if isinstance(data, dict) and "content" in data and len(data) == 1:
                        content = data["content"]
            except Exception:
                pass # Keep raw content if parsing fails
            
            # Skip empty messages
            if not content:
                continue
                
            messages.append(Message(role=role, content=content))
            
        return messages
        
    except Exception as e:
        logger.error(f"Failed to load history for conversation {conversation_id}: {e}")
        return []
