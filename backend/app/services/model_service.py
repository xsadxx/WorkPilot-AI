from collections.abc import Iterator

from openai import OpenAI

from app.core.secrets import decrypt_secret
from app.models import ModelConfig


def stream_chat(model_config: ModelConfig, messages: list[dict[str, str]]) -> Iterator[tuple[str, int | None]]:
    client = OpenAI(api_key=decrypt_secret(model_config.api_key_encrypted), base_url=model_config.base_url, timeout=60.0)
    stream = client.chat.completions.create(
        model=model_config.model_name,
        messages=messages,
        stream=True,
        stream_options={"include_usage": True},
    )
    for chunk in stream:
        if chunk.choices:
            delta = chunk.choices[0].delta.content or ""
            if delta:
                yield delta, None
        if chunk.usage is not None:
            yield "", chunk.usage.completion_tokens
