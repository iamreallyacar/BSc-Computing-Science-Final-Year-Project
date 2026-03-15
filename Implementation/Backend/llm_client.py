"""LLM client for communicating with the Ollama API.

This module provides the LLMClient class which handles HTTP requests to a
local or remote Ollama instance for text generation and evaluation.
"""

import logging
import random
import string
from typing import Optional
import requests
from . import config

# Set up logging to help with debugging long runs
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class LLMClient:
    """Client for Ollama LLM interactions via HTTP API.

    Attributes:
        model: The name of the LLM model to use.
        timeout: Request timeout in seconds.
        base_url: The base URL of the Ollama server.
        api_endpoint: The full API endpoint for generation.
        use_fake: Whether to use simulated data instead of API calls.
    """

    def __init__(self,
                 model: str,
                 timeout: int = 180,
                 base_url: str = "http://localhost:11434",
                 use_fake: bool = None):
        """Initializes the LLMClient with model and connection details.

        Args:
            model: The name of the model (e.g., 'llama3').
            timeout: Maximum time to wait for a response.
            base_url: The URL where Ollama is running.
            use_fake: If True, returns synthetic data. Defaults to config value.
        """
        self.model = model
        self.timeout = timeout
        self.base_url = base_url
        self.api_endpoint = f"{self.base_url}/api/generate"
        self.use_fake = (use_fake
                         if use_fake is not None else config.USE_FAKE_DATA)

    def generate(self, prompt: str) -> Optional[str]:
        """Sends a prompt to the Ollama API and returns the response.

        Args:
            prompt: The text prompt to send to the model.

        Returns:
            Optional[str]: The generated text response, or None if an error
                occurred.
        """
        if self.use_fake:
            # Check if this is an evaluation prompt (contains Step 1/Step 2)
            if "Step 1: Feature Analysis" in prompt:
                fake_response = (
                    "Step 1: Feature Analysis\n"
                    "- Feature A: Met - Random observation for testing.\n"
                    "- Feature B: Partially Met - Some issues in fake data.\n"
                    "- Feature C: Not Met - Not applicable.\n\n"
                    "Step 2: Final Scoring\n"
                    "Justification: The answer was evaluated using fake data "
                    "logic. It performed adequately for a simulation.\n"
                    "Score: 4")
            else:
                # Generic fake response
                length = random.randint(50, 200)
                chars = (string.ascii_letters + string.digits + " " +
                         string.punctuation)
                fake_response = "".join(
                    random.choice(chars) for _ in range(length))

            logger.info("Generated fake data (USE_FAKE_DATA=True)")
            return fake_response

        payload = {
            "model": self.model, 
            "prompt": prompt, 
            "stream": False,
            "options": {"num_predict": 1024}
        }

        try:
            response = requests.post(self.api_endpoint,
                                     json=payload,
                                     timeout=self.timeout)
            response.raise_for_status()

            data = response.json()
            return data.get("response", "").strip()

        except requests.exceptions.Timeout:
            logger.error("Ollama API timeout after %d seconds.", self.timeout)
            return None
        except requests.exceptions.RequestException as e:
            logger.error("Ollama API error: %s", e)
            return None
        except Exception:  # pylint: disable=broad-except
            logger.exception("Unexpected error calling LLM")
            return None

    def query(self, prompt: str, marker: str = None) -> Optional[str]:
        """Queries the LLM and optionally extracts text after a marker.

        Args:
            prompt: The text prompt to send.
            marker: An optional string marker to split the response by.

        Returns:
            Optional[str]: The extracted text or full response.
        """
        response = self.generate(prompt)
        if response and marker:
            # Case-insensitive marker split
            lower_response = response.lower()
            lower_marker = marker.lower()
            if lower_marker in lower_response:
                idx = lower_response.find(lower_marker)
                return response[idx + len(marker):].strip()
        return response
