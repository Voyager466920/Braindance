# Braindance

연구 아이디어를 제안하고, 별도 에이전트가 만든 반례로 검증하며, 후속 실험에서 유용했던 조상 아이디어를 다시 사용하는 연구 자동화 CLI다. [ARIS](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep) 스킬과 [Darwin Gödel Machine](https://arxiv.org/abs/2505.22954)의 아이디어를 활용한다.

**v0.18** · [Premover 두 계보의 재실험과 재검증 호출 제거 결과](docs/REPLICATION.md)

[소스](src/) · [테스트](tests/) · [문서](docs/) · [실행 예제](examples/) · [실험 기록](docs/HISTORY.md)

## 시작하기

Python 3.10 이상을 사용한다. 생성 코드를 격리 실행하는 실험에는 Linux와 libseccomp가 필요하다. 기본 모델 호출에는 인증된 Claude Code와 Codex CLI를 사용하며 사용료가 발생할 수 있다.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[lab]'
braindance doctor
braindance aris install
braindance skills
```

오프라인 설치 파일이 있으면 `braindance aris install --archive aris.tar.gz`를 사용한다. 모델 호출 없이 검증하려면 저장소 루트에서 `python -m unittest discover`를 실행한다.

## 목적별 명령

| 목적 | 명령 | 문서 |
|---|---|---|
| 원본 ARIS 스킬 실행 | `braindance aris run` | [ARIS와 이중 진화](docs/DUAL.md) |
| 문헌 조사, 노블티 체크, 적대적 검토 | `braindance skills` | [기본 CLI](docs/CLI.md) |
| 격리된 검색 에이전트 진화 | `braindance dgm` | [에이전트](docs/EVOLUTION.md) |
| 여러 계보 탐색과 교차 상속 | `braindance swarm` | [비동기 탐색](docs/SWARM.md) |
| 정체된 계보의 형제 비교 | `braindance adaptive` | [기여도 측정](docs/ADAPTIVE.md) |
| 실패 재사용과 다양성 탐색 | `braindance frontier` | [탐색 실험](docs/FRONTIER.md) |
| 계약 변경, 독립 반례, 조상 보상 | `braindance evolve` | [v0.12 실험](docs/EVOLVE.md) |
| 독립 탐색과 문제·평가법 생성 | `braindance explore` | [v0.13 실험](docs/EXPLORE.md) |
| 고정 전제 안에서 연구 탐색 | `braindance explore --contract` | [v0.14 제약 설정과 결과](docs/SCOPE.md) |
| 세 연구자의 독립 전략 진화 | `braindance council` | [v0.15 실험](docs/COUNCIL.md) |
| 주제별 특성 발견과 제거 실험 | `braindance explore --traits` | [특성 검증](docs/TRAITS.md) |
| Premover 필수 조건과 대조 실험 | `braindance specialize` | [4개 방식 비교](docs/STRICT.md) |
| Premover 재실험과 독립 심사 2회 | `braindance replicate` | [재실험 보고서](docs/REPLICATION.md) |

## 저장소 구조

[연구 엔진](src/braindance_research/)의 진입점은 [app.py](src/braindance_research/app.py)다. 기존 CLI와 [bd_* 모듈](src/compat/)은 계속 사용할 수 있다.

| 폴더 | 역할 |
|---|---|
| [agents](src/braindance_research/agents/) | DGM 에이전트 수정과 격리 검증 |
| [search](src/braindance_research/search/) | 계보별 탐색, 교차 상속, 다양성 유지 |
| [experiments](src/braindance_research/experiments/) | 벤치마크와 대조 실험 |
| [integrations](src/braindance_research/integrations/) | ARIS, 스킬, 문헌 검색 |
| [common](src/braindance_research/common/) | 실행 세션, CLI 옵션, JSON 입출력 |

- `tests/`에는 단위 테스트와 보관된 실험의 회귀 테스트가 있다.
- `examples/`에는 단독 실행 예제와 실험 입력이 있다.
- `records/`는 [실험별 원본 기록](docs/HISTORY.md)을 보관한다. 새 실행은 별도 `runs/` 폴더를 사용한다.

기본 연구 명령은 macOS에서도 사용할 수 있다. 실험 결과는 합성 입력의 CPU 측정이며 실제 NPU와 로봇 배포 성능은 별도로 검증해야 한다.
