# 새벽 알람 에이전트 — 작업 규칙

- 답변·문서·커밋 메시지는 한글. 명령어·경로·코드·고유 명칭만 원래 표기.
- 구조와 실행 명령은 README.md가 갖는다. 여기에는 이 저장소만의 규칙만 둔다.

## 금지
- API 키를 코드·화면 JS·매니페스트·커밋에 넣지 않는다. 키는 `.env`(git 제외)와 GitHub Secrets에만.
- 화면에서 남이 쓴 글(공지·기사)을 `innerHTML`로 넣지 않는다. `textContent`만 쓴다.
- 테스트에서 LLM을 진짜로 부르지 않는다(`LLM_PROVIDER=rule`).
- 의존성은 버전을 고정한다. GitHub Actions의 외부 액션은 커밋 SHA로 고정한다.
- 사건별 가정값(`EVENT_EXTRA_MIN`)을 공개 자료로 잰 값처럼 말하지 않는다.

## 확인
- 바꾼 뒤 `python tasks.py check`.
- 화면을 바꿨으면 `python tasks.py run`으로 직접 열어 로딩·오류·빈 결과 화면까지 본다.
- 제출 ZIP은 `python tasks.py zip`으로만 만든다(커밋된 파일만 담긴다).
