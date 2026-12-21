# Braindance

**v0.18** · [Premover 두 계보의 재실험과 재검증 호출 제거 결과](REPLICATION.md)

**v0.17** · [필수 특성 선발, 적대적 검증과 Premover 4개 방식 비교](STRICT.md)

**v0.16** · [연구 대상의 고유 특성 검증과 3개 방식 비교](TRAITS.md)

**v0.15** · [세 연구자의 탐색 전략 진화와 Premover 실험](COUNCIL.md)

**v0.14** · [연구 전제 설정](SCOPE.md) · [NPU VLA 예제](npu_vla.json) · [오디오 예제](audio_contract.json)

연구 아이디어를 제안하고, 별도 에이전트가 만든 반례로 검증하며, 후속 실험에서 유용했던 조상 아이디어를 다시 사용하는 연구 자동화 CLI다. [ARIS](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep) 스킬과 [Darwin Gödel Machine](https://arxiv.org/abs/2505.22954)의 아이디어를 활용한다.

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
| 원본 ARIS 스킬 실행 | `braindance aris run` | [ARIS와 이중 진화](DUAL.md) |
| 문헌 조사, 노블티 체크, 적대적 검토 | `braindance skills` | [기본 CLI](CLI.md) |
| 격리된 검색 에이전트 진화 | `braindance dgm` | [에이전트](EVOLUTION.md) |
| 여러 계보 탐색과 교차 상속 | `braindance swarm` | [비동기 탐색](SWARM.md) |
| 정체된 계보의 형제 비교 | `braindance adaptive` | [기여도 측정](ADAPTIVE.md) |
| 실패 재사용과 다양성 탐색 | `braindance frontier` | [탐색 실험](FRONTIER.md) |
| 계약 변경, 독립 반례, 조상 보상 | `braindance evolve` | [v0.12 실험](EVOLVE.md) |
| 독립 탐색과 문제·평가법 생성 | `braindance explore` | [v0.13 실험](EXPLORE.md) |
| 고정 전제 안에서 연구 탐색 | `braindance explore --contract` | [v0.14 제약 설정과 결과](SCOPE.md) |
| 세 연구자의 독립 전략 진화 | `braindance council` | [v0.15 실험](COUNCIL.md) |
| 주제별 특성 발견과 제거 실험 | `braindance explore --traits` | [특성 검증](TRAITS.md) |
| Premover 필수 조건과 대조 실험 | `braindance specialize` | [4개 방식 비교](STRICT.md) |
| Premover 재실험과 독립 심사 2회 | `braindance replicate` | [재실험 보고서](REPLICATION.md) |

## 저장소 구조

- `braindance.py`는 명령을 각 실행 모듈로 전달한다. 기존 `bd_*` 모듈 이름은 유지했다.
- `braindance_research/`에 세대 진행, 계약 컴파일, 공통 측정, 심사, 보상 로직이 있다.
- `test_*.py` 파일에 회귀 테스트가 있다. [실험 기록](HISTORY.md)과 실행 예제는 저장소 루트에 있다.
