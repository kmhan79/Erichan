import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
KLING_ACCESS_KEY = os.getenv("KLING_ACCESS_KEY", "")
KLING_SECRET_KEY = os.getenv("KLING_SECRET_KEY", "")

BASE_DIR = Path(__file__).parent.parent
EPISODES_DIR = BASE_DIR / "episodes"
SHORTS_MD = BASE_DIR / "Shorts.md"

EPISODES_DIR.mkdir(exist_ok=True)

CLAUDE_MODEL = "claude-sonnet-4-6"
DALLE_MODEL = "dall-e-3"
DALLE_SIZE = "1024x1792"   # 9:16 세로 비율
KLING_MODEL = "kling-v1-6"
KLING_DURATION = "10"      # 10초

BANNED_CHARACTERS = [
    "carrot", "sausage", "egg", "mushroom", "onion",
    "raw meat", "raw beef", "raw chicken", "kiwi"
]
BANNED_WORDS = [
    "tear", "crying", "lonely", "blood", "exploding", "trash",
    "screaming", "knife", "blade", "scissors", "refusing",
    "pushing away", "running away", "label", "text", "numbers"
]
