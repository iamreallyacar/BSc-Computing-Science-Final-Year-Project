import requests
import logging
import random
import string
import json
from typing import Optional
from . import config

# Set up logging to help with debugging long runs
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class LLMClient:
    """
    Client for Ollama LLM interactions via HTTP API.
    """
    def __init__(self, model: str, timeout: int = 180, base_url: str = "http://localhost:11434"):
        """
        Sets model, timeout and API base URL.
        """
        self.model = model
        self.timeout = timeout
        self.base_url = base_url
        self.api_endpoint = f"{self.base_url}/api/generate"

    def generate(self, prompt: str) -> Optional[str]:
        """
        Sends prompt to Ollama API.
        """
        if config.USE_FAKE_DATA:
            # Generate random gibberish for testing
            length = random.randint(50, 200)
            chars = string.ascii_letters + string.digits + " " + string.punctuation
            fake_response = ''.join(random.choice(chars) for _ in range(length))
            logger.info("Generated fake data (USE_FAKE_DATA=True)")
            return fake_response

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False
        }

        try:
            response = requests.post(
                self.api_endpoint, 
                json=payload, 
                timeout=self.timeout
            )
            response.raise_for_status()
            
            data = response.json()
            return data.get("response", "").strip()
            
        except requests.exceptions.Timeout:
            logger.error(f"Ollama API timeout after {self.timeout} seconds.")
            return None
        except requests.exceptions.RequestException as e:
            logger.error(f"Ollama API error: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error calling LLM: {str(e)}")
            return None

    def query(self, prompt: str, marker: str = None) -> Optional[str]:
        """
        Queries LLM, optionally extracting text after marker.
        """
        response = self.generate(prompt)
        if response and marker and marker in response:
            return response.split(marker, 1)[-1].strip()
        return response
