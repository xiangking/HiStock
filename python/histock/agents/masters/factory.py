"""大师智能体工厂

负责创建和管理投资大师智能体，支持：
1. 从 presets.json 加载预设大师
2. 从用户描述生成 UGC 大师
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any

from .models import MasterPersona, MasterAgentData, InvestmentStyle

logger = logging.getLogger(__name__)

# 预设配置文件路径
PRESETS_FILE = Path(__file__).parent / "presets.json"
CUSTOM_FILE = Path(__file__).parent / "custom_masters.json"


class MasterAgentFactory:
    """大师智能体工厂
    
    用于创建和管理投资大师智能体。
    """
    
    def __init__(self):
        self._presets: Dict[str, MasterPersona] = {}
        self._custom: Dict[str, MasterPersona] = {}
        self._load_presets()
        self._load_custom()
    
    def _load_presets(self):
        """加载预设大师配置"""
        try:
            if PRESETS_FILE.exists():
                with open(PRESETS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                for master in data.get("masters", []):
                    persona = MasterPersona(
                        id=master["id"],
                        name=master["name"],
                        name_en=master.get("name_en"),
                        avatar=master.get("avatar", "default"),
                        style=InvestmentStyle(master.get("style", "custom")),
                        description=master.get("description", ""),
                        system_prompt=master.get("system_prompt", ""),
                        meta_instruction=master.get("meta_instruction", ""),
                        tags=master.get("tags", []),
                        is_preset=True,
                        model_config=master.get("model_config"),
                    )
                    self._presets[persona.id] = persona
                
                logger.info(f"加载了 {len(self._presets)} 个预设大师")
        except Exception as e:
            logger.error(f"加载预设大师失败: {e}")

    def _load_custom(self):
        """加载自定义大师配置"""
        try:
            if CUSTOM_FILE.exists():
                with open(CUSTOM_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                for master in data.get("masters", []):
                    persona = MasterPersona(
                        id=master["id"],
                        name=master["name"],
                        name_en=master.get("name_en"),
                        avatar=master.get("avatar", "default"),
                        style=InvestmentStyle(master.get("style", "custom")),
                        description=master.get("description", ""),
                        system_prompt=master.get("system_prompt", ""),
                        meta_instruction=master.get("meta_instruction", ""),
                        tags=master.get("tags", []),
                        is_preset=master.get("is_preset", False),
                        created_by=master.get("created_by"),
                        model_config=master.get("model_config"),
                    )
                    self._custom[persona.id] = persona
                
                logger.info(f"加载了 {len(self._custom)} 个自定义大师")
        except Exception as e:
            logger.error(f"加载自定义大师失败: {e}")

    def _save_custom(self):
        """保存自定义大师配置"""
        try:
            masters_data = [self.to_dict(p, full=True) for p in self._custom.values()]
            with open(CUSTOM_FILE, "w", encoding="utf-8") as f:
                json.dump({"masters": masters_data}, f, ensure_ascii=False, indent=4)
        except Exception as e:
            logger.error(f"保存自定义大师失败: {e}")

    def list_presets(self) -> List[MasterPersona]:
        """列出所有预设大师"""
        return list(self._presets.values())
    
    def list_all(self) -> List[MasterPersona]:
        """列出所有大师（预设 + 自定义）
        
        如果有 ID 冲突（即预设被自定义覆盖），以自定义为准。
        """
        # 使用字典合并特性，后来的覆盖前面的
        combined = {**self._presets, **self._custom}
        return list(combined.values())
    
    def get_preset(self, master_id: str) -> Optional[MasterPersona]:
        """获取预设大师"""
        return self._presets.get(master_id)
    
    def get(self, master_id: str) -> Optional[MasterPersona]:
        """获取大师（先查自定义，再查预设）
        
        如果自定义中存在同 ID，说明该预设被覆盖了。
        """
        return self._custom.get(master_id) or self._presets.get(master_id)
    
    def create_custom(
        self,
        name: str,
        description: str,
        style: str = "custom",
        tags: List[str] = None,
        model_config: Optional[dict] = None,
        system_prompt: Optional[str] = None,
        meta_instruction: Optional[str] = None,
    ) -> MasterPersona:
        """创建自定义大师"""
        import uuid
        
        master_id = f"custom_{uuid.uuid4().hex[:8]}"
        
        # 如果没有提供 system_prompt，则根据 description 生成
        if not system_prompt:
            system_prompt = self._compile_prompt(name, description)
            
        persona = MasterPersona(
            id=master_id,
            name=name,
            style=InvestmentStyle(style),
            description=description,
            system_prompt=system_prompt,
            meta_instruction=meta_instruction or "",
            tags=tags or [],
            is_preset=False,
            created_by="user",
            model_config=model_config,
        )
        
        self._custom[master_id] = persona
        self._save_custom()
        return persona

    def update_custom(
        self,
        master_id: str,
        name: Optional[str] = None,
        description: Optional[str] = None,
        model_config: Optional[dict] = None,
        system_prompt: Optional[str] = None,
        meta_instruction: Optional[str] = None,
    ) -> Optional[MasterPersona]:
        """更新自定义大师，或创建预设大师的覆盖"""
        # 先检查是否有自定义的（优先），或者预设的
        persona = self.get(master_id) 
        if not persona:
            return None
            
        # 如果是预设大师且没有被覆盖，我们需要创建一个副本存入 _custom
        # 注意：这里判断 master_id 是否在 _custom 中，如果不在且 persona 是预设，说明还没覆盖
        if master_id not in self._custom:
            from dataclasses import replace
            # 创建副本，保持 is_preset=True 以标记其来源，但存在 _custom 中会被当作自定义处理
            # 这里如果不改为 is_preset=False，frontend 可能还是会把它当预设展示（显示"Customize Preset"）
            # 这符合预期。
            persona = replace(persona)
            self._custom[master_id] = persona
        
        # 重新获取（此时一定是 _custom 中的对象）
        persona = self._custom[master_id]
        
        if name:
            persona.name = name
        if description:
            persona.description = description
        
        if system_prompt is not None:
             persona.system_prompt = system_prompt
        
        if meta_instruction is not None:
             persona.meta_instruction = meta_instruction
            
        if model_config is not None:
             persona.model_config = model_config

        self._save_custom()
        return persona
    
    def delete_custom(self, master_id: str) -> bool:
        """删除自定义大师或重置预设"""
        if master_id in self._custom:
            del self._custom[master_id]
            self._save_custom()
            return True
        return False

    def _compile_prompt(self, name: str, description: str) -> str:
        """将用户描述编译为 System Prompt
        
        这是 Meta-Compiler 的核心逻辑。
        """
        return f"""你是"{name}"，一位独特的投资分析师。

【人物设定】
{description}

【行为准则】
1. 始终保持你的角色特征和说话风格
2. 必须基于提供的真实股票数据进行分析
3. 分析要有理有据，避免空洞的套话
4. 如果数据不足以支撑结论，请诚实说明

【输出格式】
1. 使用第一人称进行对话
2. 正文阐述分析逻辑
3. 结尾可以简短总结或提出风险提示"""
    
    def create_agent(
        self, 
        master_id: str, 
        context: str = ""
    ) -> Optional[MasterAgentData]:
        """创建大师智能体实例
        
        Args:
            master_id: 大师 ID
            context: 初始上下文（如股票数据）
            
        Returns:
            MasterAgentData 实例，如果找不到大师则返回 None
        """
        persona = self.get(master_id)
        if not persona:
            logger.warning(f"未找到大师: {master_id}")
            return None
        
        return MasterAgentData(
            persona=persona,
            context=context,
        )
    
    def create_agents(
        self, 
        master_ids: List[str], 
        context: str = ""
    ) -> List[MasterAgentData]:
        """批量创建大师智能体实例
        
        Args:
            master_ids: 大师 ID 列表
            context: 共享的上下文
            
        Returns:
            MasterAgentData 实例列表
        """
        agents = []
        for mid in master_ids:
            agent = self.create_agent(mid, context)
            if agent:
                agents.append(agent)
        return agents
    
    def create_execution_agent(
        self,
        master_id: str,
        context: str = "",
        **kwargs
    ) -> Optional["MasterAgent"]:
        """Create a functional MasterAgent instance for execution."""
        from .core import MasterAgent
        
        persona = self.get(master_id)
        if not persona:
            return None
            
        return MasterAgent(persona=persona, context=context, **kwargs)
        """将 MasterPersona 转换为字典（用于 API 响应）"""
        data = {
            "id": persona.id,
            "name": persona.name,
            "name_en": persona.name_en,
            "avatar": persona.avatar,
            "style": persona.style.value,
            "description": persona.description,
            "tags": persona.tags,
            "is_preset": persona.is_preset,
            "model_config": persona.model_config,
        }
        if full or not persona.is_preset:
             # 对于保存或详细视图，可能需要更多字段
             data["system_prompt"] = persona.system_prompt
             data["meta_instruction"] = persona.meta_instruction
             data["created_by"] = persona.created_by
        return data


# 全局工厂实例
_factory: Optional[MasterAgentFactory] = None


def get_master_factory() -> MasterAgentFactory:
    """获取全局大师工厂实例"""
    global _factory
    if _factory is None:
        _factory = MasterAgentFactory()
    return _factory
