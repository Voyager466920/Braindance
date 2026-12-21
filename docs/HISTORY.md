# 이전 버전


**v0.11** · [연구 질문 진화와 실패 재사용](FRONTIER.md) · [두 주제의 3자 비교](../records/frontier_trial.json)

`braindance frontier`는 문제와 평가 조건을 함께 진화시키고, 실행 구조와 성능이 다른 후보를 보존한다. 다음 가설을 만들 때 과거 실패와 탈락한 형제의 측정 결과도 사용한다.

**v0.10** · [정체 시 형제 비교와 메커니즘 제거 실험](ADAPTIVE.md) · [VLA·오디오 비교 자료](../records/adaptive_trial.json)

`braindance adaptive`는 정체된 계보에서만 교차 자식을 만들고 같은 부모의 독립 자식과 경쟁시킨다. 기준 함수, 부모, 기능을 켠 자식과 끈 자식을 같은 입력으로 측정한다.

**v0.9** · [계보별 최소 10세대와 교차 상속 대조 실험](DEPTH.md) · [40개 후보와 측정 기록](../records/depth_trial.json)

`braindance depth`는 각 계보의 직전 구현을 상속하고 별도 기준 함수로 정답과 실행 시간을 검사한다. `--cross both`로 두 조건을 비교할 수 있다.

**v0.8** · [비동기 연구 계보와 교차 상속](SWARM.md) · [세 방식의 익명 비교 원본](../records/swarm_trial.json)

`braindance swarm`은 연구 계보마다 준비되는 대로 후속 실험을 시작한다. 아이디어와 실행 가능한 문헌 검색 에이전트를 함께 교차 상속하며, 선행연구와 과거 실험 기록을 구분해 확인한다.

**v0.7** · [Quality-Diversity 병렬 계보 탐색](QD.md) · [NPU·VLA 실행 기록](../records/qd_trial.json)

`braindance qd`는 연구 방향마다 별도의 에이전트 코드, 스킬, 역할 그래프와 실험 기록을 유지한다. 기존 계보를 병렬로 개선하면서 매 라운드 새 방향도 탐색한다.

**v0.6** · [개방형 연구 탐색과 10세대 비교](OPEN.md) · [실험 코드와 평가 원본](../records/open_trial.json)

`braindance open`은 문제와 문헌을 입력받아 세대마다 가설, 대조군, 기각 조건과 별도의 Python 실험을 생성한다. 실험 결과와 반론을 다음 연구 에이전트와 아이디어에 반영한다. 실행 가능한 축소 실험에 초점을 둔다.

**v0.5** · [실측 기반 선택과 10세대 비교](EXPERIMENT.md) · [후보, 원시 시간, 심사 결과](../records/experiment.json)

Linux에서 `python -m pip install '.[lab]'`과 `braindance aris install`로 시작한다. `braindance dual --experiment vla --confirm`은 CPU 대리 실험을 수행한다. 신뢰하는 자체 측정기를 연결할 수도 있다. 필수 인자와 재생 방법은 실험 문서에 있다.

**v0.4** · [ARIS 전체 설치와 이중 진화 실험](DUAL.md) · [NPU·VLA 후보와 외부 심사 원본](../records/trial.json)

```bash
python -m pip install .
braindance aris install
braindance aris doctor
braindance aris run idea-discovery "Mobile NPU VLA overlap"
```

원본은 `braindance aris run`으로 실행한다. 연구 에이전트와 가설을 함께 바꾸는 Linux 자동 탐색은 `braindance dual`을 사용한다. 아래의 짧은 별칭은 Braindance 자체 절차다.

**v0.3** · [실행 코드, 스킬, 에이전트 연결 진화 및 6세대 실험](EVOLUTION.md)

Linux에서 설치 후 `braindance dgm --generations 6 --width 4 --run lab`으로 시작한다. 이 모드는 모델 로그인 없이 실행된다. 실제 문헌 조사에 적용하려면 `braindance discover "VLA inference overlap" --agent runs/lab/champion.json`을 사용한다.
