"""Agent 2: Shorts 비디오 — Kling AI API로 이미지→비디오 7개 생성"""

import asyncio
import base64
import time
from pathlib import Path

import httpx
import jwt

from .config import KLING_ACCESS_KEY, KLING_SECRET_KEY, KLING_MODEL, KLING_DURATION, EPISODES_DIR

KLING_BASE_URL = "https://api.klingai.com"
POLL_INTERVAL = 10   # 초
MAX_WAIT = 600       # 최대 대기 시간 (초)


def get_kling_token() -> str:
    payload = {
        "iss": KLING_ACCESS_KEY,
        "exp": int(time.time()) + 1800,
        "nbf": int(time.time()) - 5,
    }
    return jwt.encode(
        payload,
        KLING_SECRET_KEY,
        algorithm="HS256",
        headers={"alg": "HS256", "typ": "JWT"},
    )


def kling_headers() -> dict:
    return {
        "Authorization": f"Bearer {get_kling_token()}",
        "Content-Type": "application/json",
    }


def image_to_base64(image_path: Path) -> str:
    return base64.b64encode(image_path.read_bytes()).decode()


async def create_video_task(client: httpx.AsyncClient, image_path: Path, prompt: str) -> str:
    """Kling 비디오 생성 작업 제출 → task_id 반환"""
    payload = {
        "model_name": KLING_MODEL,
        "image": image_to_base64(image_path),
        "prompt": prompt,
        "negative_prompt": "blur, distortion, watermark, human face, people, text, logo",
        "cfg_scale": 0.5,
        "mode": "std",
        "duration": KLING_DURATION,
    }
    response = await client.post(
        "/v1/videos/image2video",
        headers=kling_headers(),
        json=payload,
        timeout=60,
    )
    response.raise_for_status()
    data = response.json()
    if data.get("code") != 0:
        raise RuntimeError(f"Kling API 오류: {data.get('message')}")
    return data["data"]["task_id"]


async def poll_video_task(client: httpx.AsyncClient, task_id: str) -> str:
    """작업 완료까지 폴링 → 다운로드 URL 반환"""
    start = time.time()
    while True:
        elapsed = int(time.time() - start)
        if elapsed > MAX_WAIT:
            raise TimeoutError(f"비디오 생성 타임아웃 ({MAX_WAIT}초 초과)")

        response = await client.get(
            f"/v1/videos/image2video/{task_id}",
            headers=kling_headers(),
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()

        if data.get("code") != 0:
            raise RuntimeError(f"Kling API 오류: {data.get('message')}")

        status = data["data"]["task_status"]
        if status == "succeed":
            return data["data"]["task_result"]["videos"][0]["url"]
        elif status == "failed":
            reason = data["data"].get("task_status_msg", "알 수 없는 오류")
            raise RuntimeError(f"비디오 생성 실패: {reason}")

        print(f"    ⏳ 상태: {status} ({elapsed}s 경과)")
        await asyncio.sleep(POLL_INTERVAL)


async def download_video(url: str, output_path: Path):
    async with httpx.AsyncClient(timeout=120) as dl_client:
        response = await dl_client.get(url)
        response.raise_for_status()
        output_path.write_bytes(response.content)


async def process_scene(
    client: httpx.AsyncClient,
    scene: dict,
    topic: str,
    episode_dir: Path,
):
    sc_id = scene["id"]
    image_path = episode_dir / f"{topic}SC{sc_id}.png"
    video_path = episode_dir / f"{topic}SC{sc_id}.mp4"

    if video_path.exists():
        print(f"  ✅ SC{sc_id}: 이미 존재, 건너뜀")
        return

    if not image_path.exists():
        print(f"  ⚠️  SC{sc_id}: 이미지 파일 없음 ({image_path.name}), 건너뜀")
        return

    print(f"  🎬 SC{sc_id}: 비디오 생성 제출 중... ({scene['character_kr']} / {scene['emotion']})")

    for attempt in range(1, 4):
        try:
            task_id = await create_video_task(client, image_path, scene["kling_prompt"])
            print(f"  🔄 SC{sc_id}: task_id={task_id}")
            video_url = await poll_video_task(client, task_id)
            await download_video(video_url, video_path)
            print(f"  ✅ SC{sc_id}: 저장 완료 → {video_path.name}")
            return
        except Exception as e:
            if attempt == 3:
                print(f"  ❌ SC{sc_id}: 생성 실패 — {e}")
            else:
                wait = 15 * attempt
                print(f"  ⚠️  SC{sc_id}: 오류, {wait}초 후 재시도 ({attempt}/3) — {e}")
                await asyncio.sleep(wait)


class ShortsVideoAgent:
    async def run_async(self, script_data: dict, parallel: bool = False):
        topic = script_data["topic"]
        episode_dir = EPISODES_DIR / topic
        episode_dir.mkdir(parents=True, exist_ok=True)

        print(f"\n🎬 Agent 2: Shorts 비디오 생성 시작 — {topic}")

        async with httpx.AsyncClient(base_url=KLING_BASE_URL) as client:
            if parallel:
                # 병렬 처리 (Kling API 동시 요청 허용 시)
                tasks = [
                    process_scene(client, scene, topic, episode_dir)
                    for scene in script_data["scenes"]
                ]
                await asyncio.gather(*tasks)
            else:
                # 순차 처리 (기본값 — API 안정성 우선)
                for scene in script_data["scenes"]:
                    await process_scene(client, scene, topic, episode_dir)

        print(f"✅ Agent 2 완료")

    def run(self, script_data: dict, parallel: bool = False):
        asyncio.run(self.run_async(script_data, parallel))
