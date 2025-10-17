import os
import json
from openai import OpenAI
from functools import wraps
from dotenv import load_dotenv

load_dotenv()

def retry_json_decode(max_retries=3):
    def decorator(func):
        @wraps(func)
        def wrapper(self, messages, model="deepseek-chat", requires_json=False):
            # 转换消息角色
            converted_messages = self._convert_message_roles(messages)
            
            if not requires_json:
                return func(self, converted_messages, model, requires_json)
            
            for attempt in range(max_retries):
                try:
                    return func(self, converted_messages, model, requires_json)
                except json.JSONDecodeError:
                    if attempt == max_retries - 1:
                        return []
                    continue
            
        return wrapper
    return decorator

class LLM:
    def __init__(self, base_url="https://api.deepseek.com", api_key=None):
        if api_key is None:
            api_key = os.getenv("DEEPSEEK_API_KEY")
            
        if not api_key:
            raise ValueError("DeepSeek API key not found. Please set DEEPSEEK_API_KEY in .env file")
        
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url
        )
    
    def _convert_message_roles(self, messages):
        """转换不支持的 role 值为标准值"""
        role_mapping = {
            'developer': 'system',  # 将 developer 映射为 system
            'agent': 'assistant',   # 将 agent 映射为 assistant
            'bot': 'assistant',     # 将 bot 映射为 assistant
            'human': 'user',        # 将 human 映射为 user
        }
        
        converted_messages = []
        for msg in messages:
            converted_msg = msg.copy()
            role = msg.get('role', '').lower()
            
            # 如果角色在映射表中，进行转换
            if role in role_mapping:
                converted_msg['role'] = role_mapping[role]
            # 如果角色不在标准列表中，默认为 user
            elif role not in ['system', 'user', 'assistant', 'tool']:
                converted_msg['role'] = 'user'
                
            converted_messages.append(converted_msg)
        
        return converted_messages

    @retry_json_decode()
    def prompt(self, messages, model="deepseek-chat", requires_json=False):
        # 消息角色转换已经在装饰器中完成
        response = self.client.chat.completions.create(
            model=model,
            messages=messages,  # 这里已经是转换后的消息
            stream=False
        )
        response = response.choices[0].message.content
        if requires_json:
            response = json.loads(response)
        return response
    
    def prompt_stream(self, messages, model="deepseek-chat"):
        converted_messages = self._convert_message_roles(messages)
        response = self.client.chat.completions.create(
            model=model,
            messages=converted_messages,
            stream=True
        )
        for chunk in response:
            if chunk.choices[0].delta.content is not None:
                yield chunk.choices[0].delta.content
