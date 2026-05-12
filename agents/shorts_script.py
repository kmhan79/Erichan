"""Agent 0: Shorts 대본 — Claude API로 7장면 대본+프롬프트 전체 생성"""

import json
import re
from datetime import date
from pathlib import Path

import anthropic

from .config import (
    ANTHROPIC_API_KEY, CLAUDE_MODEL, SHORTS_MD, EPISODES_DIR,
    BANNED_CHARACTERS, BANNED_WORDS
)

SYSTEM_PROMPT_TEMPLATE = """당신은 숏츠 콘텐츠 전문 작가입니다. 아래 제작 규칙을 완벽히 숙지하고 있습니다.

{shorts_rules}

---

## 출력 형식 규칙 (반드시 준수)

반드시 아래 JSON 스키마만 출력하세요. 마크다운 코드블록, 설명, 주석 전부 금지.

{{
  "topic": "주제",
  "created_at": "날짜 (YYYY-MM-DD)",
  "title": "제목 (숫자+반전 공식 중 하나 적용)",
  "description": "설명란 (핵심만 2~3줄, 마지막 줄에 쿠팡 파트너스 언급)",
  "fixed_comment": "고정댓글 (체크리스트 형식, 이모지 사용)",
  "reels_caption": "릴스용 캡션 (해시태그 10개 포함)",
  "scenes": [
    {{
      "id": 1,
      "character": "캐릭터 영문명",
      "character_kr": "캐릭터 한국어명",
      "emotion": "감정명 (감정 14가지 중 하나)",
      "emotion_voice": "Grok 음성 키워드 (3~5단어)",
      "dialogue": "대사 (반드시 '나 ~인데'로 시작, SC3은 구독유도 포함)",
      "dialogue_length": 글자수,
      "location_kr": "장소 한국어",
      "location_en": "장소 영문 (장소 목록 그대로)",
      "angle": "앵글명",
      "angle_en": "앵글 영문 키워드 (앵글 목록 그대로)",
      "composition": "구도명",
      "image_prompt": "DALL-E 3용 이미지 프롬프트 (대사/목소리 절대 포함 금지, 영문만)",
      "kling_prompt": "Kling 비디오용 동작 묘사 (영문, 캐릭터 동작+카메라무브 위주 20~40단어)"
    }}
  ]
}}

## 검증 체크리스트 (JSON 생성 전 스스로 확인)
- 모든 대사가 '나 ~인데'로 시작하는가
- SC1~SC2, SC4~SC7 대사 글자 수 75~85자인가
- SC3 대사 95~100자이며 '이런 꿀팁 매일 받고 싶으면 구독 눌러줘~' 포함인가
- 7장면 모두 다른 캐릭터인가
- 7장면 모두 다른 감정인가
- 7장면 모두 다른 장소인가
- 7장면 모두 다른 앵글인가
- 비교 구도(좌우 비교)가 최대 2개인가
- 금지 캐릭터({banned_chars}) 사용하지 않았는가
- image_prompt에 대사/음성 없는가
"""


def build_system_prompt() -> str:
    rules = SHORTS_MD.read_text(encoding="utf-8")
    banned = ", ".join(BANNED_CHARACTERS)
    return SYSTEM_PROMPT_TEMPLATE.format(
        shorts_rules=rules,
        banned_chars=banned,
    )


def validate_scenes(scenes: list) -> list[str]:
    errors = []
    emotions_used = set()
    chars_used = set()
    locations_used = set()
    angles_used = set()

    for s in scenes:
        sc_id = s.get("id", "?")
        dialogue = s.get("dialogue", "")
        length = len(dialogue)

        if not dialogue.startswith("나 "):
            errors.append(f"SC{sc_id}: 대사가 '나 '로 시작하지 않음")

        if sc_id == 3:
            if not (95 <= length <= 105):
                errors.append(f"SC{sc_id}: 글자수 {length} (95~100 필요)")
            if "구독" not in dialogue:
                errors.append(f"SC{sc_id}: 구독 유도 문구 없음")
        else:
            if not (70 <= length <= 90):
                errors.append(f"SC{sc_id}: 글자수 {length} (75~85 필요)")

        if s.get("emotion") in emotions_used:
            errors.append(f"SC{sc_id}: 감정 중복 — {s.get('emotion')}")
        emotions_used.add(s.get("emotion"))

        if s.get("character") in chars_used:
            errors.append(f"SC{sc_id}: 캐릭터 중복 — {s.get('character')}")
        chars_used.add(s.get("character"))

        if s.get("location_kr") in locations_used:
            errors.append(f"SC{sc_id}: 장소 중복 — {s.get('location_kr')}")
        locations_used.add(s.get("location_kr"))

        if s.get("angle") in angles_used:
            errors.append(f"SC{sc_id}: 앵글 중복 — {s.get('angle')}")
        angles_used.add(s.get("angle"))

        image_prompt = s.get("image_prompt", "")
        if any(bw in image_prompt.lower() for bw in BANNED_WORDS):
            errors.append(f"SC{sc_id}: image_prompt에 금지 단어 포함")

    return errors


def extract_json(text: str) -> dict:
    text = text.strip()
    # 코드블록 제거
    text = re.sub(r"```(?:json)?\s*", "", text)
    text = re.sub(r"```\s*$", "", text)
    # 첫 { 부터 마지막 } 까지 추출
    start = text.find("{")
    end = text.rfind("}") + 1
    if start == -1 or end == 0:
        raise ValueError("JSON을 찾을 수 없습니다")
    return json.loads(text[start:end])


def save_markdown(data: dict, path: Path):
    scenes = data["scenes"]
    lines = [
        f"# {data['title']}",
        f"**주제:** {data['topic']}  |  **생성일:** {data['created_at']}",
        "",
        "---",
        "",
        "## 7장면 대본",
        "",
    ]

    for s in scenes:
        lines += [
            f"### SC{s['id']} — {s['character_kr']} ({s['emotion']})",
            f"- **대사({s['dialogue_length']}자):** {s['dialogue']}",
            f"- **장소:** {s['location_kr']}  |  **앵글:** {s['angle']}  |  **구도:** {s['composition']}",
            "",
        ]

    lines += [
        "---",
        "",
        "## DALL-E 3 이미지 프롬프트",
        "",
    ]
    for s in scenes:
        lines += [f"**SC{s['id']}:**", f"```", s["image_prompt"], "```", ""]

    lines += [
        "---",
        "",
        "## Kling 비디오 프롬프트",
        "",
    ]
    for s in scenes:
        voice = s["emotion_voice"]
        dialogue = s["dialogue"]
        lines += [
            f"**SC{s['id']} ({s['character_kr']}):**",
            f"*음성(Grok용):* {voice}",
            f"*대사:* {dialogue}",
            f"*Kling 동작:* {s['kling_prompt']}",
            "",
        ]

    lines += [
        "---",
        "",
        "## 장면별 정리표",
        "",
        "| SC | 캐릭터 | 감정 | 장소 | 앵글 | 구도 | 글자수 |",
        "|----|--------|------|------|------|------|--------|",
    ]
    for s in scenes:
        lines.append(
            f"| SC{s['id']} | {s['character_kr']} | {s['emotion']} "
            f"| {s['location_kr']} | {s['angle']} | {s['composition']} | {s['dialogue_length']} |"
        )

    lines += [
        "",
        "---",
        "",
        "## 메타데이터",
        "",
        f"**제목:** {data['title']}",
        "",
        f"**설명란:**",
        data["description"],
        "",
        f"**고정댓글:**",
        data["fixed_comment"],
        "",
        f"**릴스 캡션:**",
        data["reels_caption"],
    ]

    path.write_text("\n".join(lines), encoding="utf-8")


class ShortsScriptAgent:
    def __init__(self):
        self.client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    def run(self, topic: str, max_retries: int = 2) -> dict:
        print(f"\n📝 Agent 0: Shorts 대본 생성 시작 — {topic}")

        episode_dir = EPISODES_DIR / topic
        episode_dir.mkdir(parents=True, exist_ok=True)

        json_path = episode_dir / "script.json"
        md_path = episode_dir / "script.md"

        if json_path.exists():
            print(f"  ✅ 기존 대본 로드: {json_path}")
            return json.loads(json_path.read_text(encoding="utf-8"))

        system = build_system_prompt()
        user_msg = (
            f"주제: {topic}\n"
            f"오늘 날짜: {date.today().isoformat()}\n\n"
            f"위 규칙에 따라 {topic}을 주제로 한 숏츠 7장면 대본 전체를 JSON으로 생성해주세요."
        )

        for attempt in range(1, max_retries + 2):
            print(f"  🤖 Claude 호출 중... (시도 {attempt})")
            response = self.client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=8000,
                system=system,
                messages=[{"role": "user", "content": user_msg}],
            )

            raw = response.content[0].text
            try:
                data = extract_json(raw)
            except (ValueError, json.JSONDecodeError) as e:
                print(f"  ⚠️  JSON 파싱 실패: {e}")
                if attempt > max_retries:
                    raise
                continue

            data.setdefault("topic", topic)
            data.setdefault("created_at", date.today().isoformat())

            errors = validate_scenes(data.get("scenes", []))
            if errors:
                print(f"  ⚠️  검증 오류 {len(errors)}건:")
                for err in errors:
                    print(f"     - {err}")
                if attempt > max_retries:
                    print("  ⚠️  오류 있지만 저장 진행 (수동 확인 필요)")
                else:
                    user_msg += f"\n\n수정 요청 — 아래 오류를 고쳐 다시 JSON만 출력:\n" + "\n".join(errors)
                    continue

            json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            save_markdown(data, md_path)
            print(f"  ✅ 대본 저장 완료: {json_path.name}, {md_path.name}")
            return data

        raise RuntimeError("대본 생성 실패")
