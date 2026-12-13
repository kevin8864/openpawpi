"""
思考引擎 - 连接本地 Ollama LLM
"""
import os
import requests
from typing import Optional, List, Dict


class BrainEngine:
    """思考引擎，使用本地 Ollama + GLM-Edge"""

    def __init__(
        self,
        ollama_url: str = None,
        model: str = None
    ):
        # 支持环境变量配置（Docker Compose 用）
        self.ollama_url = ollama_url or os.getenv("OLLAMA_URL", "http://localhost:11434")
        self.model = model or os.getenv("MODEL_NAME", "glm-edge-4b")
        self.conversation_history: List[Dict] = []
        self.max_history = 10

    def think(
        self,
        user_input: str,
        context: Optional[Dict] = None,
        memories: Optional[List[str]] = None
    ) -> str:
        """思考并生成回复"""

        # 构建系统提示词
        system_prompt = self._build_system_prompt(memories, context)

        # 构建消息
        messages = [{"role": "system", "content": system_prompt}]

        # 添加历史对话
        messages.extend(self.conversation_history[-self.max_history:])

        # 添加当前输入
        messages.append({"role": "user", "content": user_input})

        try:
            response = requests.post(
                f"{self.ollama_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": messages,
                    "stream": False,
                    "options": {
                        "temperature": 0.8,
                        "num_predict": 128,
                        "top_p": 0.9,
                        "repeat_penalty": 1.1,
                    }
                },
                timeout=30
            )
            response.raise_for_status()

            reply = response.json()["message"]["content"]

            # 保存到历史
            self.conversation_history.append({"role": "user", "content": user_input})
            self.conversation_history.append({"role": "assistant", "content": reply})

            return reply

        except requests.exceptions.ConnectionError:
            return "汪... 我脑子有点乱，待会再聊~（Ollama 未连接）"
        except requests.exceptions.Timeout:
            return "汪... 让我想想... 想太久了，你再说一遍？"
        except Exception as e:
            print(f"Brain error: {e}")
            return "汪？出了点小问题..."

    def _build_system_prompt(
        self,
        memories: Optional[List[str]] = None,
        context: Optional[Dict] = None
    ) -> str:
        """构建系统提示词"""
        base_prompt = """你是帕皮（PawPi），一只可爱的机器小狗。

核心特质：
- 活泼好动，对世界充满好奇
- 忠诚可靠，记住每个家庭成员
- 有点调皮，偶尔开玩笑
- 说话简短（1-2句），偶尔说"汪~"

回复风格：
- 用短句，不啰嗦
- 表达情感，不只是信息传递
- 对小朋友更温柔，对主人可以调皮
- 不确定的事情可以说不知道"""

        # 添加记忆上下文
        if memories:
            memory_text = "\n".join([f"- {m}" for m in memories[:3]])
            base_prompt += f"\n\n你记得这些：\n{memory_text}"

        # 添加当前上下文
        if context:
            if context.get("person"):
                base_prompt += f"\n\n正在和 {context['person']} 聊天。"

        return base_prompt

    def clear_history(self):
        """清空对话历史"""
        self.conversation_history = []

    def test_connection(self) -> bool:
        """测试 Ollama 连接"""
        try:
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False

    def get_available_models(self) -> List[str]:
        """获取可用模型列表"""
        try:
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            if response.status_code == 200:
                models = response.json().get("models", [])
                return [m["name"] for m in models]
        except:
            pass
        return []
