# Braindance

**v0.11** · [연구 질문 진화와 실패 재사용](FRONTIER.md) · [두 주제의 3자 비교](frontier_trial.json)

`braindance frontier`는 문제와 평가 조건을 함께 진화시키고, 실행 구조와 성능이 다른 후보를 보존한다. 다음 가설을 만들 때 과거 실패와 탈락한 형제의 측정 결과도 사용한다.

**v0.10** · [정체 시 형제 비교와 메커니즘 제거 실험](ADAPTIVE.md) · [VLA·오디오 비교 자료](adaptive_trial.json)

`braindance adaptive`는 정체된 계보에서만 교차 자식을 만들고 같은 부모의 독립 자식과 경쟁시킨다. 기준 함수, 부모, 기능을 켠 자식과 끈 자식을 같은 입력으로 측정한다.

**v0.9** · [계보별 최소 10세대와 교차 상속 대조 실험](DEPTH.md) · [40개 후보와 측정 기록](depth_trial.json)

`braindance depth`는 각 계보의 직전 구현을 상속하고 별도 기준 함수로 정답과 실행 시간을 검사한다. `--cross both`로 두 조건을 비교할 수 있다.

**v0.8** · [비동기 연구 계보와 교차 상속](SWARM.md) · [세 방식의 익명 비교 원본](swarm_trial.json)

`braindance swarm`은 연구 계보마다 준비되는 대로 후속 실험을 시작한다. 아이디어와 실행 가능한 문헌 검색 에이전트를 함께 교차 상속하며, 선행연구와 과거 실험 기록을 구분해 확인한다.

**v0.7** · [Quality-Diversity 병렬 계보 탐색](QD.md) · [NPU·VLA 실행 기록](qd_trial.json)

`braindance qd`는 연구 방향마다 별도의 에이전트 코드, 스킬, 역할 그래프와 실험 기록을 유지한다. 기존 계보를 병렬로 개선하면서 매 라운드 새 방향도 탐색한다.

**v0.6** · [개방형 연구 탐색과 10세대 비교](OPEN.md) · [실험 코드와 평가 원본](open_trial.json)

`braindance open`은 문제와 문헌을 입력받아 세대마다 가설, 대조군, 기각 조건과 별도의 Python 실험을 생성한다. 실험 결과와 반론을 다음 연구 에이전트와 아이디어에 반영한다. 실행 가능한 축소 실험에 초점을 둔다.

**v0.5** · [실측 기반 선택과 10세대 비교](EXPERIMENT.md) · [후보, 원시 시간, 심사 결과](experiment.json)

Linux에서 `python -m pip install '.[lab]'`과 `braindance aris install`로 시작한다. `braindance dual --experiment vla --confirm`은 CPU 대리 실험을 수행한다. 신뢰하는 자체 측정기를 연결할 수도 있다. 필수 인자와 재생 방법은 실험 문서에 있다.

**v0.4** · [ARIS 전체 설치와 이중 진화 실험](DUAL.md) · [NPU·VLA 후보와 외부 심사 원본](trial.json)

```bash
python -m pip install .
braindance aris install
braindance aris doctor
braindance aris run idea-discovery "Mobile NPU VLA overlap"
```

원본은 `braindance aris run`으로 실행한다. 연구 에이전트와 가설을 함께 바꾸는 Linux 자동 탐색은 `braindance dual`을 사용한다. 아래의 짧은 별칭은 Braindance 자체 절차다.

**v0.3** · [실행 코드, 스킬, 에이전트 연결 진화 및 6세대 실험](EVOLUTION.md)

Linux에서 설치 후 `braindance dgm --generations 6 --width 4 --run lab`으로 시작한다. 이 모드는 모델 로그인 없이 실행된다. 실제 문헌 조사에 적용하려면 `braindance discover "VLA inference overlap" --agent runs/lab/champion.json`을 사용한다.

A CLI for exploring research ideas with Claude, challenging them with Codex and evolving the procedure across candidates. Inspired by the [Darwin Gödel Machine](https://arxiv.org/abs/2505.22954) and [ARIS](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep).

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
| braindance deep-research "topic" | arXiv와 Semantic Scholar에서 두 차례 검색하고 초록 근거 지도 생성 |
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
6. runs/<name>/state.json은 모델 호출 기록, 출처 캐시, 미완료 단계, 후보와 조상 관계를 보존한다. champion.json은 최고점 절차이며 morning.md에 모든 후보와 외부 조회 오류를 표시한다. 동일 작업에서 후보 상한을 늘리면 계보 탐색이 계속된다. 점수 상승만으로 다른 연구 문제에서의 개선을 주장할 수 없다.

## 외부 세션과 검증

기본 실행은 CLI를 직접 호출한다. 별도 실행 환경에서 모델 세션을 관리할 때만 BD_EXCHANGE를 빈 전용 디렉터리로 설정한다. 이 모드에서는 각 단계가 생성한 HASH.request.json을 읽고 담당 세션이 HASH.response.json에 요구된 JSON과 고유 _session 값을 원자적으로 작성해야 진행된다. 심판에게는 해당 요청 하나만 전달한다. 식별자는 자체 신고이므로 접근 격리와 신뢰성은 운영자가 관리한다. 재실행 외에는 디렉터리를 공유하지 않는다.

```bash
python -m unittest -v
```

테스트는 네트워크와 모델을 모의 처리한다. DGM 작업자 테스트는 Linux와 libseccomp가 필요하다. 실험 사례는 PILOT.md를 참조한다. 스킬은 bd_skills.py에 직접 편집 가능한 Markdown 문자열로 포함되어 있다. ARIS의 research-lit, idea-creator, novelty-check, kill-argument, research-review, experiment-audit, experiment-plan, meta-optimize에서 설계 원칙을 참고해 새로 작성했다.
