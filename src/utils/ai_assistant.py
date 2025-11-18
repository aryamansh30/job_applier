import ollama
from loguru import logger

class AIAssistant:
    def __init__(self, config):
        self.config = config
        self.model = config.get('settings', {}).get('ollama_model', 'llama2')
        
    def generate_answer(self, question: str, job: dict, config: dict) -> str:
        try:
            response = ollama.chat(model=self.model, messages=[
                {
                    'role': 'user',
                    'content': f"Generate a brief professional answer for this job application question: {question}"
                }
            ])
            return response['message']['content'][:500]
        except:
            return ""
            
    def test_connection(self) -> bool:
        try:
            ollama.list()
            return True
        except:
            return False