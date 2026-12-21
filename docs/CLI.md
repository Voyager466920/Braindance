# 기본 명령과 운영법

## 설치

macOS 또는 Linux, Python 3.10+, Claude Code와 Codex CLI가 필요하다. 시스템에 인증된 두 CLI를 사용한다. 프로젝트를 내려받은 폴더에서 다음 명령을 실행한다.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
braindance doctor
claude auth status
codex login status
braindance skills
```

doctor는 실행 파일 경로만 확인한다. 인증은 각 CLI에서 수행한다. CLI 설정에 따라 구독 한도나 API 비용이 소모된다. 먼저 한 후보로 시작한다.

```bash
braindance discover "Overlap vision and action work for SmolVLA on a single Qualcomm HTP" --run pilot
braindance overnight "Overlap vision and action work for SmolVLA on a single Qualcomm HTP" --run night --candidates 8 --hours 8 --calls 120
braindance status
cat runs/night/morning.md
```

같은 작업을 이어갈 때는 동일한 명령과 실행 이름을 사용한다. discover에서 overnight으로 전환할 때는 별도 실행 이름을 지정한다. --candidates는 누적 목표, --calls는 누적 CLI 호출 상한, --hours는 이번 시작 시점부터의 제한이다. 셋 중 하나가 먼저 충족되면 종료한다. 한 후보는 기본 10회, 이후 변이당 최소 1회가 추가된다. 재시도도 집계한다. CLI 내부 토큰 사용량이나 금액을 직접 제한하지 않는다. 절전 모드에서는 로컬 작업이 진행되지 않는다.

## ARIS 사용자를 위한 명령

| 명령 | 동작 |
|---|---|
| braindance /idea-discovery "topic" | 두 대안 탐색 후 한 후보에 집중 |
| braindance deep-research "topic" | arXiv와 Semantic Scholar로 두 차례 검색하고 필요하면 Claude WebSearch로 보완하고 초록 근거 지도 생성 |
| braindance novelty-check "claim" | 주장을 고정하고 Claude와 Codex가 다른 검색어로 유사 연구 확인 |
| braindance adversarial-review "claim" | 같은 고정 주장 절차에서 가장 강한 기각 논리와 수정안 확인 |
| braindance idea-validation "claim" --logs pilot.txt | 고정 주장 절차에 실험 기록 제공 |
| braindance code-review "timing boundary" --code bench.py model.py | 지정된 텍스트 파일만 정적 검토 |
| braindance skills novelty | 실제 사용 프롬프트 표시 |
| braindance overnight "topic" | 후보 계보 탐색, 자동 저장, 보고서 작성 |

고정 주장 명령 세 가지는 동일한 검증 과정을 공유한다. 실험 실행·기기 제어·코드 변경은 하지 않는다. --logs가 없으면 실증 완료로 판정하지 않는다. 로그와 코드의 내용은 모델 제공자에게 전달되며, 생성된 검색어는 외부 학술 검색 서비스에 전송된다. 민감한 자료와 인증 정보는 입력에서 제외한다.

## 기본 overnight 모드의 동작 원리

1. Claude가 검색어, 문헌 지도, 대안과 실험 계획을 만든다. 검색 모듈은 논문 제목을 정규화해 중복을 줄인다. 키가 있으면 S2_API_KEY를 설정할 수 있다.
2. Codex가 반례 검색어를 따로 만들고 초록 인용, 중복 근거, 차별점, 불확실성을 제시한다. 두 출처를 채우지 못하거나 인용이 틀리면 unknown으로 낮춘다. 제목이 다른 동일 논문이나 부정확한 해석은 사람이 원문으로 확인한다. 전문 검색을 보장하지 않는다.
3. Codex가 반박하고 Claude가 실험을 수정한다. 검증 단계와 별도로 매 후보마다 새 임시 디렉터리에서 codex exec --ephemeral을 실행한다. 심판에게 이전 점수, 수정 과정, 계보와 에이전트 이름을 전달하지 않는다. 심판은 평가 모델과 같은 계열일 수 있다. CLAUDE_MODEL, CODEX_MODEL, JUDGE_MODEL로 선택할 수 있다.
4. 근거, 반증 가능성, 실행 가능성을 각각 0–4점으로 평가한다. 상한은 overlap 3, unknown 4, partial 9, plausible 12점이다. 막힌 실험과 반증된 가설은 3점 이하이다. 점수는 제안서 선별용이며 논문 신규성이나 장치 성능을 입증하지 않는다.
5. 세대 너비 --width 기본값은 2다. 이전 세대 전체에서 (0.12 + (점수/12)²)/(1+자식 수)에 비례해 부모를 선택한다. 저득점 계보도 보존한다. Claude는 부모의 약점에 따라 문헌 탐색, 발상, 실험, 수정, 변이 지침 또는 반박 단계 사용 여부 중 하나를 바꾼다. 평가기와 코드 실행 권한은 고정한다. 원본 DGM의 자유로운 소스 코드 재작성 범위보다 좁다.
6. runs/<name>/state.json은 모델 호출 기록, 출처 캐시, 미완료 단계, 후보와 조상 관계를 보존한다. champion.json에는 문헌 판정이 끝난 후보 중 최고점 절차를 저장하며 morning.md에 모든 후보와 외부 조회 오류를 표시한다. 동일 작업에서 후보 상한을 늘리면 계보 탐색이 계속된다. 점수 상승만으로 다른 연구 문제에서의 개선을 주장할 수 없다.

## 외부 세션과 검증

기본 실행은 CLI를 직접 호출한다. 별도 실행 환경에서 모델 세션을 관리할 때만 BD_EXCHANGE를 빈 전용 디렉터리로 설정한다. 이 모드에서는 각 단계가 생성한 HASH.request.json을 읽고 담당 세션이 HASH.response.json에 요구된 JSON과 고유 _session 값을 원자적으로 작성해야 진행된다. 심판에게는 해당 요청 하나만 전달한다. 식별자는 자체 신고이므로 접근 격리와 신뢰성은 운영자가 관리한다. 재실행 외에는 디렉터리를 공유하지 않는다.

```bash
python -m unittest -v
```

테스트는 네트워크와 모델을 모의 처리한다. DGM 작업자 테스트는 Linux와 libseccomp가 필요하다. 실험 사례는 [파일럿](PILOT.md)를 참조한다. 스킬은 src/braindance_research/integrations/bd_skills.py에 직접 편집 가능한 Markdown 문자열로 포함되어 있다. ARIS의 research-lit, idea-creator, novelty-check, kill-argument, research-review, experiment-audit, experiment-plan, meta-optimize에서 설계 원칙을 참고해 새로 작성했다.

### 소스 트리에서 실행하기

일반 설치와 편집 가능 설치에서는 기존 명령과 모듈 이름을 그대로 쓴다. 설치 없이 저장소 루트에서 직접 실행할 때는 `python src/braindance.py --help`를 사용한다. 기존 `bd_*` 모듈까지 직접 가져오려면 Linux와 macOS에서 `export PYTHONPATH="$PWD/src:$PWD/src/compat${PYTHONPATH:+:$PYTHONPATH}"`를 먼저 실행한다.

### 핵심 논문 지정과 문헌 검색 장애

```bash
braindance novelty-check "Reduce VLA action steps during instruction delivery" --anchor 2605.12160
```

`--anchor`는 필수 비교 논문의 arXiv ID다. 여러 번 지정할 수 있고, 특정 버전이 필요하면 `2605.12160v2`처럼 입력한다. 키워드 검색 전에 arXiv ID로 논문을 조회한다. 모델이 생성한 검색어는 공백을 정리한 뒤 최대 180자로 줄인다. 인용문은 기존과 같이 초록에 포함된 20~180자여야 한다.

arXiv 검색 결과가 비었을 때 긴 검색어의 앞 세 단어로 한 번 더 검색한다. 429 응답은 해당 서비스 전체에 Retry-After를 적용하고, 지시가 없으면 5분간 재요청을 멈춘다. 저장된 검색 결과는 계속 사용한다. Semantic Scholar 키는 선택 사항이며 환경 변수 S2_API_KEY로 전달한다.

키워드별로 두 서비스 중 한 곳이라도 초록을 제공하지 못하면 Claude CLI의 WebSearch를 별도 세션에서 호출한다. 검색어가 Claude와 웹 검색 서비스에 전달된다. Claude 로그인과 WebSearch 사용 권한이 필요하며 별도 Semantic Scholar 키는 필요 없다. 검색 한 번은 누적 `--calls` 한 번으로 계산하며 Claude 사용량에 포함된다. `BD_WEBSEARCH=0`으로 끌 수 있다. 직접 ID 조회, BD_EXCHANGE 모드에서는 호출하지 않는다.

웹 검색에서 받은 제목·URL·연도 중 실제 도구 결과에 등장한 arXiv ID만 최대 3개 조회한다. ID와 제목이 일치해야 하며 초록과 날짜는 arXiv에서 가져온다. arXiv 키워드 검색과 웹 검색은 서로 다른 발견 경로로 세지만 초록 출처는 모두 arXiv다. 같은 제목은 한 편으로 센다. 두 경로로 보완된 검색어의 장애는 retrieval.recovered에 기록한다.

초록을 확보한 검색 경로가 두 개 미만이거나, 복구하지 못한 요청 실패가 있거나, 지정한 논문과의 직접 비교가 빠지면 긍정적 참신성 판정을 unknown으로 보류한다. 이미 확인된 중복(overlap)은 유지한다. morning.md의 novelty 항목에서 retrieval과 coverage_warnings를 확인할 수 있다. 이 확인은 문헌 검색을 사용하는 discover, overnight, novelty-check 등의 공통 제안 절차에 적용한다. deep-research는 문헌 조사까지만 수행한다.


### 문헌 검증 보류와 재개

`unknown` 후보의 아이디어, 반박, 실험 계획과 심사 결과는 state.json과 morning.md에 남는다. 부모 추첨과 champion.json 저장에서는 제외한다. 문헌 판정이 끝난 후보가 하나도 없으면 `phase`는 `exploration`이고 기존 champion.json도 제거한다. 이때 남은 후보는 부모 없이 초기 정책으로 탐색한다. 여기서 문헌 판정 완료는 overlap, partial, plausible을 뜻하며 실험 성공을 의미하지 않는다.

`braindance status`로 보류 중인 후보 ID를 확인한다. 검색 제한이 풀린 뒤 같은 입력과 같은 `--run`으로 다시 실행하면 후보 상한에 도달했어도 보류된 문헌 검증을 먼저 재시도한다. 필요하면 누적 호출 한도 `--calls`를 높인다. 정상 응답은 캐시를 재사용하고 실패하거나 비어 있던 검색을 다시 시도한다. 기존 반박과 계획을 보존하고 문헌 판정을 갱신한다. 심사에 전달할 자료가 바뀐 경우에만 외부 심사를 다시 요청한다. 변경 전 판정과 근거는 후보의 `review_history`에 보관한다. 검증된 후보가 생기면 `phase`가 `evolution`으로 바뀌고 이후 세대의 부모 선발을 재개한다.
