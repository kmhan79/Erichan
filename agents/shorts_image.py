"""Agent 1: Shorts 이미지 — DALL-E 3 API로 7개 이미지 생성 및 저장"""

import time
import httpx
from pathlib import Path

import openai

from .config import OPENAI_API_KEY, DALLE_MODEL, DALLE_SIZE, EPISODES_DIR


class ShortsImageAgent:
    def __init__(self):
        self.client = openai.OpenAI(api_key=OPENAI_API_KEY)

    def generate_image(self, prompt: str) -> str:
        """이미지 생성 후 URL 반환"""
        response = self.client.images.generate(
            model=DALLE_MODEL,
            prompt=prompt,
            size=DALLE_SIZE,
            quality="hd",
            n=1,
        )
        return response.data[0].url

    def download_image(self, url: str, output_path: Path):
        response = httpx.get(url, timeout=60)
        response.raise_for_status()
        output_path.write_bytes(response.content)

    def run(self, script_data: dict, force: bool = False):
        topic = script_data["topic"]
        episode_dir = EPISODES_DIR / topic
        episode_dir.mkdir(parents=True, exist_ok=True)

        print(f"\n🖼️  Agent 1: Shorts 이미지 생성 시작 — {topic}")

        for scene in script_data["scenes"]:
            sc_id = scene["id"]
            output_path = episode_dir / f"{topic}SC{sc_id}.png"

            if output_path.exists() and not force:
                print(f"  ✅ SC{sc_id}: 이미 존재, 건너뜀")
                continue

            prompt = scene["image_prompt"]
            print(f"  🎨 SC{sc_id}: 이미지 생성 중... ({scene['character_kr']} / {scene['emotion']})")

            for attempt in range(1, 4):
                try:
                    url = self.generate_image(prompt)
                    self.download_image(url, output_path)
                    print(f"  ✅ SC{sc_id}: 저장 완료 → {output_path.name}")
                    break
                except openai.RateLimitError:
                    wait = 20 * attempt
                    print(f"  ⏳ SC{sc_id}: 요청 한도 초과, {wait}초 대기 후 재시도...")
                    time.sleep(wait)
                except openai.BadRequestError as e:
                    print(f"  ❌ SC{sc_id}: 콘텐츠 정책 거부 — {e}")
                    print(f"     프롬프트 확인 필요: {prompt[:80]}...")
                    break
                except Exception as e:
                    if attempt == 3:
                        print(f"  ❌ SC{sc_id}: 생성 실패 — {e}")
                    else:
                        print(f"  ⚠️  SC{sc_id}: 오류 발생, 재시도 ({attempt}/3) — {e}")
                        time.sleep(5)

            # DALL-E 3는 분당 5회 제한 (유료 플랜 기준)
            time.sleep(2)

        print(f"✅ Agent 1 완료")
