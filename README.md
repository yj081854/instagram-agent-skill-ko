# 인스타그램 에이전트 스킬 (한국어판)

인스타그램 계정 운영을 도와주는 클로드(Claude) 스킬 13개예요. 무료, MIT 라이선스, 가입도 API 키도 연결할 것도 없어요.

- 26가지 훅 공식으로 **릴스 대본**을 쓰고, 촬영하기 전에 훅 점수를 매겨줘요.
- 내 분야에서 **실제로 잘 되는 릴스**를 찾아, 각 계정 평균보다 몇 배 잘 됐는지 순위를 매겨줘요.
- **캡션**을 쓰고, 피드에서 "... 더 보기" 전에 실제로 보이는 부분을 미리 보여줘요.
- **프로필**을 100점 만점으로 채점하고 감점된 부분을 다시 써줘요.
- **일주일 계획**을 짜줘요.
- 그리고 **휴머나이저**가 초안에서 AI 티 나는 표현을 걷어내 줘요.

**내가 승인하기 전엔 아무것도 게시되지 않아요.** 스킬은 쓰고, 게시는 내가 해요.

> 이 저장소는 [Jake Schincariol](https://opusjake.ai)의 원본 [instagram-agent-skill](https://github.com/Jakeschincariol/instagram-agent-skill)을 MIT 라이선스에 따라 한국어 사용자용으로 고친 버전이에요. 원본 영문 README는 [README.en.md](README.en.md)에 있어요.

## 설치

### 방법 1. 클로드에게 붙여넣기 (가장 쉬움)

Claude Code에 아래를 그대로 붙여넣으세요.

```
https://github.com/ywn6002-pixel/instagram-agent-skill-ko

이 스킬 설치하고, /ig-reel이 작동하는지 확인해 줘.
```

### 방법 2. 직접 복사

```bash
git clone https://github.com/ywn6002-pixel/instagram-agent-skill-ko.git
cp -r instagram-agent-skill-ko/skills/ig-* ~/.claude/skills/
```

### 방법 3. 플러그인으로

```
/plugin marketplace add ywn6002-pixel/instagram-agent-skill-ko
/plugin install instagram-agent-ko
```

특정 프로젝트에서만 쓰려면 같은 폴더들을 그 프로젝트의 `.claude/skills/` 안에 복사하면 돼요. Claude Code가 없다면 원하는 `SKILL.md` 하나를 일반 클로드 대화 맨 앞에 붙여넣어도 작동해요. 다만 파이썬 도구 5개는 쓸 수 없어요.

### 설치 후 10분: 내 말투 설정 (중요)

[`templates/voice.md`](templates/voice.md)를 `~/.claude/instagram/voice.md`로 복사해서 채우세요. 아니면 클로드에게 내 릴스 대본이나 캡션 3개를 주고 "이걸로 내 voice.md 써줘"라고 하면 돼요.

모든 스킬이 이 파일을 읽어요. 릴스는 결국 내 입으로 말해야 하니까, 내가 절대 안 할 말투로 써진 대본은 초안이 아니라 재촬영 거리예요.

## 13개 스킬

| 명령어 | 하는 일 |
| --- | --- |
| `/ig-reel` | 아이디어 하나를 릴스로. [26가지 공식](skills/ig-reel/hooks.json)으로 훅 3개를 뽑아 채점하고, 대본, 화면 텍스트, 시간별 비트 시트까지. |
| `/ig-viral` | 내 분야에서 잘 되는 릴스를 찾아 계정 평균 대비 배수로 순위를 매기고, 훅 공식을 이름 붙여 스와이프 파일로 정리. |
| `/ig-caption` | 캡션 작성과 검사. 피드에서 "더 보기" 전에 보이는 부분을 미리 보여줘요. |
| `/ig-carousel` | 넘기는 게시물. 넘기고 싶게 만드는 표지, 장별 문구, 1080x1350 이미지 파일. |
| `/ig-story` | 오늘의 스토리 순서, 스티커별 역할, DM으로 이어지는 흐름. |
| `/ig-profile` | [12항목 채점표](skills/ig-profile/rubric.json)로 프로필을 100점 만점 채점하고, 고칠 순서대로 다시 써줘요. |
| `/ig-plan` | 한 주 계획. 뭘, 어떤 형식으로, 언제 올릴지와 소통할 계정 10개. |
| `/ig-human` | 휴머나이저. 실제로 실행되는 스크립트 2개. |
| `/ig-comment` | 다른 사람 게시물에 달 댓글. 게시물 성격에 맞춰 9가지 유형 중 골라 써요. "🔥🔥🔥"는 절대 안 써요. |
| `/ig-reply` | 내 게시물 댓글 답장. 키워드 / 잠재 고객 / 내용 / 질문 / 응원 / 잡음으로 나누고 그 순서대로 답해요. |
| `/ig-dm` | 키워드 전달, 첫 메시지, 협업 제안, 후속 메시지 2번. 딱 두 번. |
| `/ig-repurpose` | 영상, 팟캐스트, 뉴스레터 하나를 각각 따로 봐도 되는 일주일 치 릴스와 캐러셀로. |
| `/ig-audit` | 이미 올린 게시물 분석. 조회수가 아니라 계정 평균 대비 배수와 도달 대비 공유로 순위를 매겨요. |

## 실제로 실행되는 도구

외부 패키지도, 인터넷 연결도, 업로드도 없어요. 내 컴퓨터에서 내 글만 처리해요.

```bash
python hookscore.py hooks.txt              # 훅 후보 순위 매기기
python beats.py script.txt --target 30     # 촬영 전에 대본 시간 재기
python caption.py caption.txt --keywords "카페 창업,릴스 마케팅"
python humanize.py draft.txt --report      # AI 티 걷어내고 바뀐 부분 보여주기
python detect.py draft.txt                 # 5가지 기준으로 채점
python swipe.py captured.tsv --out ~/.claude/instagram/swipe.md
```

> **Windows 사용자:** 위 명령의 `python`을 그대로 쓰세요. 원본 문서의 `python3`은 Windows에서 Microsoft Store 바로가기로 연결되는 경우가 많아요.

자세한 예시 출력과 원작자의 측정 결과는 [README.en.md](README.en.md)에 있어요.

## 한국어판에서 바뀐 점

- **한국어 README와 말투 템플릿.** [`templates/voice.md`](templates/voice.md)가 한국어로 되어 있고, 기본 결과물 언어와 존댓말 스타일(해요체 / 합니다체 / 반말)을 정하는 칸이 있어요. 원본 템플릿은 [`templates/voice.en.md`](templates/voice.en.md)에 있어요.
- **스킬마다 한국어판 안내 추가.** 각 `SKILL.md` 맨 위에 "voice.md에 정한 언어로 쓸 것", "Windows에서는 `python`으로 실행할 것", "점수 도구는 영어 기준이니 한국어 점수는 참고만 할 것"을 넣었어요.
- **플러그인 이름** `instagram-agent-ko`. 원본과 같이 설치해도 충돌하지 않아요.

## 꼭 알아야 할 한계

- **릴스 도구 2개는 한국어를 읽어요.** `beats.py`는 한국어를 글자(음절) 수로 시간을 재고(기본 분당 330음절, 말이 느리면 `--spm 300`), `hookscore.py`는 한국어 훅을 한국어 표현 기준으로 채점해요. 다만 한국어 기준은 사람이 정한 목록이라 점수는 체크리스트로 보고, 훅은 꼭 소리 내 읽어 보세요. `caption.py`, `detect.py`, `humanize.py`, `swipe.py`는 아직 영어 단어 목록 기준이라 한국어 점수는 참고만 하세요.
- **인스타그램에 직접 게시하지 않아요.** 자동 게시, 자동 댓글, 자동 팔로우, 자동 DM은 [인스타그램 이용약관](https://help.instagram.com/581066165581870) 위반이라 계정이 제한될 수 있어요. 모든 스킬은 복사해서 쓸 수 있는 결과물로 끝나고, 게시는 직접 해요.
- **`/ig-viral`은 긁어오지 않고 읽어요.** 계정 10개 정도, 계정당 릴스 12개 정도를 사람 속도로, 내가 직접 띄운 브라우저에서 봐요. 비밀번호를 묻거나 대신 로그인하지 않아요.
- **숫자를 지어내지 않아요.** 내가 준 적 없는 성과 숫자가 필요하면 `{{내 숫자}}` 빈칸으로 남겨요.
- **플랫폼 규칙은 바뀌어요.** 예를 들어 해시태그 제한은 2025년 12월에 30개에서 5개로 바뀌었어요. 여기 내용과 인스타그램의 현재 동작이 다르면 인스타그램이 맞아요.

## 원작자와 라이선스

- 원작: **Jake Schincariol**, [opusjake.ai](https://opusjake.ai) · [원본 저장소](https://github.com/Jakeschincariol/instagram-agent-skill)
- 한국어판: [ywn6002-pixel](https://github.com/ywn6002-pixel)
- 라이선스: MIT. 원작자 저작권 표시는 [LICENSE](LICENSE)에 그대로 있어요.
