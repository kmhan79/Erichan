"""
숏츠 자동화 메인 실행기

사용법:
  python main.py 과일              # 대본+이미지+비디오 전체
  python main.py 과일 --only 0    # 대본만 (Agent 0)
  python main.py 과일 --only 1    # 이미지만 (Agent 1)
  python main.py 과일 --only 2    # 비디오만 (Agent 2)
  python main.py 과일 --skip 2    # 비디오 제외
  python main.py 과일 --force     # 기존 파일 덮어쓰기
"""

import argparse
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

# .env 로드
from dotenv import load_dotenv
load_dotenv()

from agents import ShortsScriptAgent, ShortsImageAgent, ShortsVideoAgent
from agents.config import ANTHROPIC_API_KEY, OPENAI_API_KEY, KLING_ACCESS_KEY


def check_api_keys(agents_to_run: set):
    missing = []
    if 0 in agents_to_run and not ANTHROPIC_API_KEY:
        missing.append("ANTHROPIC_API_KEY (Agent 0 — 대본)")
    if 1 in agents_to_run and not OPENAI_API_KEY:
        missing.append("OPENAI_API_KEY (Agent 1 — 이미지)")
    if 2 in agents_to_run and not KLING_ACCESS_KEY:
        missing.append("KLING_ACCESS_KEY (Agent 2 — 비디오)")
    if missing:
        print("❌ .env 파일에 다음 API 키가 없습니다:")
        for key in missing:
            print(f"   - {key}")
        print("\n.env.example 파일을 참고해 .env를 설정하세요.")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="숏츠 자동화 — 대본(0) → 이미지(1) → 비디오(2)"
    )
    parser.add_argument("topic", help="숏츠 주제 (예: 과일, 빨래, 냉장고)")
    parser.add_argument(
        "--only", type=int, choices=[0, 1, 2],
        help="특정 에이전트만 실행 (0=대본, 1=이미지, 2=비디오)"
    )
    parser.add_argument(
        "--skip", type=int, choices=[0, 1, 2], action="append", default=[],
        help="특정 에이전트 건너뜀 (복수 지정 가능: --skip 1 --skip 2)"
    )
    parser.add_argument(
        "--force", action="store_true",
        help="기존 파일이 있어도 덮어쓰기"
    )
    parser.add_argument(
        "--parallel-video", action="store_true",
        help="비디오를 병렬로 생성 (Kling API 동시 요청 지원 시)"
    )
    args = parser.parse_args()

    if args.only is not None:
        agents_to_run = {args.only}
    else:
        agents_to_run = {0, 1, 2} - set(args.skip)

    check_api_keys(agents_to_run)

    topic = args.topic
    script_data = None

    print(f"\n{'='*50}")
    print(f"  숏츠 자동화 시작: [{topic}]")
    print(f"  실행 에이전트: {sorted(agents_to_run)}")
    print(f"{'='*50}")

    # Agent 0: 대본 생성
    if 0 in agents_to_run:
        agent0 = ShortsScriptAgent()
        script_data = agent0.run(topic)
    else:
        # 대본 없이 시작할 경우 기존 파일 로드
        import json
        from agents.config import EPISODES_DIR
        json_path = EPISODES_DIR / topic / "script.json"
        if not json_path.exists():
            print(f"❌ 대본 파일 없음: {json_path}")
            print("먼저 Agent 0을 실행해 대본을 생성하세요.")
            sys.exit(1)
        script_data = json.loads(json_path.read_text(encoding="utf-8"))
        print(f"📄 기존 대본 로드: {json_path}")

    # Agent 1: 이미지 생성
    if 1 in agents_to_run:
        agent1 = ShortsImageAgent()
        agent1.run(script_data, force=args.force)

    # Agent 2: 비디오 생성
    if 2 in agents_to_run:
        agent2 = ShortsVideoAgent()
        agent2.run(script_data, parallel=args.parallel_video)

    # 완료 요약
    from agents.config import EPISODES_DIR
    episode_dir = EPISODES_DIR / topic
    images = list(episode_dir.glob("*.png"))
    videos = list(episode_dir.glob("*.mp4"))

    print(f"\n{'='*50}")
    print(f"  완료: [{topic}]")
    print(f"  폴더: {episode_dir}")
    print(f"  이미지: {len(images)}/7개")
    print(f"  비디오: {len(videos)}/7개")
    print(f"{'='*50}\n")


if __name__ == "__main__":
    main()
