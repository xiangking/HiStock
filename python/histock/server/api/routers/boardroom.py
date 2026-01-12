"""Boardroom API router."""

import json
from typing import List, Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from loguru import logger
from pydantic import BaseModel, Field

from histock.agents.boardroom.debate_room import DebateRoom
from histock.agents.masters.factory import get_master_factory
from histock.server.api.schemas.base import SuccessResponse
from histock.utils.model import get_model_for_agent
from agno.agent import Agent


class BoardroomStartRequest(BaseModel):
    """Request model to start a boardroom debate."""
    stock_code: str = Field(..., description="Stock code to debate")
    master_ids: List[str] = Field(..., description="List of master agent IDs to participate")
    rounds: int = Field(2, description="Number of debate rounds", ge=1, le=5)
    topic: Optional[str] = Field(None, description="Specific topic to discuss")
    factors: List[str] = Field(default_factory=list, description="List of factors to analyze")


class MasterPersonaSchema(BaseModel):
    """Schema for MasterPersona."""
    id: str
    name: str
    name_en: Optional[str] = None
    avatar: str
    style: str
    description: str
    tags: List[str]
    is_preset: bool
    llm_config: Optional[dict] = None
    system_prompt: Optional[str] = None
    meta_instruction: Optional[str] = None


def create_boardroom_router() -> APIRouter:
    """Create boardroom router."""
    router = APIRouter(prefix="/boardroom", tags=["Boardroom"])
    factory = get_master_factory()

    @router.get(
        "/masters",
        response_model=SuccessResponse[List[MasterPersonaSchema]],
        summary="Get available masters",
        description="Get a list of all available master agents (presets and custom)",
    )
    async def get_masters():
        """Get all available masters."""
        try:
            masters = factory.list_all()
            data = [
                MasterPersonaSchema(
                    id=m.id,
                    name=m.name,
                    name_en=m.name_en,
                    avatar=m.avatar,
                    style=m.style.value,
                    description=m.description,
                    tags=m.tags,
                    is_preset=m.is_preset,
                    llm_config=m.model_config,
                    system_prompt=m.system_prompt,
                    meta_instruction=m.meta_instruction,
                )
                for m in masters
            ]
            return SuccessResponse.create(
                data=data, msg="Masters retrieved successfully"
            )
        except Exception as e:
            logger.error(f"Failed to get masters: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    class CreateMasterRequest(BaseModel):
        name: str = Field(..., min_length=1, max_length=50)
        description: str = Field(..., min_length=10)
        style: str = "custom"
        tags: List[str] = []
        llm_config: Optional[dict] = None
        system_prompt: Optional[str] = None
        meta_instruction: Optional[str] = None

    class UpdateMasterRequest(BaseModel):
        name: Optional[str] = None
        description: Optional[str] = None
        llm_config: Optional[dict] = None
        system_prompt: Optional[str] = None
        meta_instruction: Optional[str] = None

    @router.post(
        "/masters",
        response_model=SuccessResponse[MasterPersonaSchema],
        summary="Create custom master",
        description="Create a new custom master agent",
    )
    async def create_master(request: CreateMasterRequest):
        try:
            persona = factory.create_custom(
                name=request.name,
                description=request.description,
                style=request.style,
                tags=request.tags,
                model_config=request.llm_config,
                system_prompt=request.system_prompt,
                meta_instruction=request.meta_instruction,
            )
            return SuccessResponse.create(
                data=MasterPersonaSchema(
                    id=persona.id,
                    name=persona.name,
                    name_en=persona.name_en,
                    avatar=persona.avatar,
                    style=persona.style.value,
                    description=persona.description,
                    tags=persona.tags,
                    is_preset=persona.is_preset,
                    model_config=persona.model_config,
                    system_prompt=persona.system_prompt,
                    meta_instruction=persona.meta_instruction,
                ),
                msg="Master created successfully"
            )
        except Exception as e:
            logger.error(f"Failed to create master: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @router.put(
        "/masters/{master_id}",
        response_model=SuccessResponse[MasterPersonaSchema],
        summary="Update custom master",
    )
    async def update_master(master_id: str, request: UpdateMasterRequest):
        try:
            persona = factory.update_custom(
                master_id,
                name=request.name,
                description=request.description,
                model_config=request.llm_config,
                system_prompt=request.system_prompt,
                meta_instruction=request.meta_instruction,
            )
            if not persona:
                raise HTTPException(status_code=404, detail="Master not found or not editable")
            
            return SuccessResponse.create(
                data=MasterPersonaSchema(
                    id=persona.id,
                    name=persona.name,
                    name_en=persona.name_en,
                    avatar=persona.avatar,
                    style=persona.style.value,
                    description=persona.description,
                    tags=persona.tags,
                    is_preset=persona.is_preset,
                    model_config=persona.model_config,
                    system_prompt=persona.system_prompt,
                    meta_instruction=persona.meta_instruction,
                ),
                msg="Master updated successfully"
            )
        except Exception as e:
            logger.error(f"Failed to update master: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @router.delete(
        "/masters/{master_id}",
        response_model=SuccessResponse,
        summary="Delete custom master",
    )
    async def delete_master(master_id: str):
        try:
            success = factory.delete_custom(master_id)
            if not success:
                raise HTTPException(status_code=404, detail="Master not found or not deletable")
            
            return SuccessResponse.create(msg="Master deleted successfully")
        except Exception as e:
            logger.error(f"Failed to delete master: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @router.post(
        "/debate/stream",
        summary="Start a streaming debate",
        description="Start a multi-agent debate and stream the messages using SSE",
    )
    async def stream_debate(request: BoardroomStartRequest):
        """Start a streaming debate."""
        try:
            # Resolve default model for boardroom
            try:
                default_model = get_model_for_agent("boardroom")
            except Exception:
                logger.info("Dedicated boardroom config not found, falling back to super_agent")
                default_model = get_model_for_agent("super_agent")
            
            # Create a simple wrapper for LLM calls with dynamic model selection
            async def boardroom_llm_caller(messages: List[dict]) -> str:
                if not messages:
                    return ""
                
                # Determine specific model to use
                # We need to find which agent this call belongs to
                # The 'messages' list's first item usually contains the system prompt which includes the agent's name
                # But a cleaner way is to inspect how this is called.
                # Currently simple wrapper signature does NOT support passing 'agent' instance directly without modifying DebateRoom.
                # However, we can use a closure if we modify DebateRoom to pass the agent context.
                
                # ...Wait, we can't easily access the agent here without changing DebateRoom signature.
                # Assuming DebateRoom calls this.
                
                # Since we haven't updated DebateRoom's call signature yet, we will use default_model for now.
                # To support per-agent model, we need to update DebateRoom._call_llm first.
                
                model = default_model
                
                # messages[0] is system persona
                # last message is current user prompt
                # in between is history
                system_prompt = messages[0]["content"]
                user_prompt = messages[-1]["content"]
                history = messages[1:-1] if len(messages) > 2 else []
                
                temp_agent = Agent(
                    model=model,
                    instructions=[system_prompt],
                    markdown=True,
                    add_datetime_to_context=True,
                )
                
                try:
                    # Agno Agent.arun will use instructions + history + query
                    response = await temp_agent.arun(user_prompt, history=history)
                    return response.content
                except Exception as e:
                    logger.error(f"Boardroom LLM call failed: {e}")
                    raise

            # Enhanced LLM Caller that handles agent model config
            from histock.utils.model import create_model_with_provider
            
            async def enhanced_llm_caller(messages: List[dict], agent: Optional[object] = None) -> str:
                target_model = default_model
                
                if agent and hasattr(agent, "persona") and agent.persona.model_config:
                    config = agent.persona.model_config
                    provider = config.get("provider")
                    model_id = config.get("model_id")
                    
                    if provider:
                        try:
                            target_model = create_model_with_provider(
                                provider=provider,
                                model_id=model_id,
                                **config.get("parameters", {})
                            )
                        except Exception as e:
                            logger.warn(f"Failed to create specific model for {agent.name}: {e}. using default.")
                
                if not messages:
                    return ""
                
                system_prompt = messages[0]["content"]
                user_prompt = messages[-1]["content"]
                history = messages[1:-1] if len(messages) > 2 else []
                
                temp_agent = Agent(
                    model=target_model,
                    instructions=[system_prompt],
                    markdown=True,
                    add_datetime_to_context=True,
                )
                
                try:
                    response = await temp_agent.arun(user_prompt, history=history)
                    return response.content
                except Exception as e:
                    logger.error(f"Boardroom LLM call failed: {e}")
                    raise

            room = DebateRoom(llm_caller=enhanced_llm_caller)

            async def generate():
                try:
                    async for chunk in room.start_debate_streaming(
                        stock_code=request.stock_code,
                        master_ids=request.master_ids,
                        rounds=request.rounds,
                        topic=request.topic,
                        factors=request.factors,
                    ):
                        # Convert DebateChunk to SSE event
                        event_data = {
                            "type": "message_complete" if chunk.is_final else "chunk",
                            "agent_id": chunk.agent_id,
                            "agent_name": chunk.agent_name,
                            "content": chunk.content,
                            "is_partial": chunk.is_partial,
                            "is_final": chunk.is_final,
                            "stance": chunk.stance,
                            "round_number": chunk.round_number,
                            "timestamp": chunk.timestamp,
                        }
                        # logger.debug(f"Router: Emitting SSE event: {event_data['type']}")
                        yield f"data: {json.dumps(event_data, ensure_ascii=False)}\n\n"
                    
                    # Yield final done signal
                    yield f"data: {json.dumps({'type': 'done'})}\n\n"
                except Exception as e:
                    logger.error(f"Error in debate stream: {e}")
                    error_chunk = {"type": "error", "error": str(e)}
                    yield f"data: {json.dumps(error_chunk)}\n\n"

            return StreamingResponse(
                generate(),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                },
            )
        except Exception as e:
            logger.error(f"Failed to start debate: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    return router
