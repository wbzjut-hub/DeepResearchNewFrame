
from openai import AsyncOpenAI
from typing import Optional, Dict, Any, AsyncGenerator
from deerflow_next.config import settings

class LLMProvider:
    _client: Optional[AsyncOpenAI] = None
    _model_name: str = ""
    _max_retries: int = 3

    @classmethod
    def get_client(cls) -> AsyncOpenAI:
        if cls._client:
            return cls._client
            
        config = settings.BasicModel
        if not config:
            # For testing without config, we might raise or handle gracefully
            pass # Let it fail if accessed
            # raise ValueError("LLM Configuration (BASIC_MODEL) not found in conf.yaml")
        
        if config:
            cls._client = AsyncOpenAI(
                api_key=config.api_key,
                base_url=config.base_url,
                max_retries=config.max_retries
            )
            cls._model_name = config.model
            cls._max_retries = config.max_retries
        return cls._client

    @classmethod
    async def achat(cls, prompt: str, system_prompt: str = "You are a helpful assistant.") -> str:
        """
        简单对话接口 (Simple Chat Interface)
        """
        client = cls.get_client()
        try:
            response = await client.chat.completions.create(
                model=cls._model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ]
            )
            return response.choices[0].message.content
        except Exception as e:
            # Simple error handling
            return f"Error calling LLM: {str(e)}"

    @classmethod
    async def astream(cls, prompt: str, system_prompt: str = "You are a helpful assistant.") -> AsyncGenerator[str, None]:
        """
        流式对话接口 (Streaming Interface)
        调用底层 LLM 的 stream=True 接口
        """
        client = cls.get_client()
        try:
            stream = await client.chat.completions.create(
                model=cls._model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                stream=True
            )
            
            async for chunk in stream:
                content = chunk.choices[0].delta.content
                if content:
                    yield content
        except Exception as e:
            yield f"[Error: {str(e)}]"
