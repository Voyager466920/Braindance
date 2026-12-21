# Braindance 0.3 · 실행 코드 진화

## 재현

Linux, Python 3.10 이상, libseccomp.so.2가 필요하다. 아래 실험은 모델 계정이나 네트워크가 필요 없다. 같은 이름으로 세대 수를 늘리면 기존 계보를 이어간다.

```bash
python -m pip install .
python -m unittest -v
for s in 17 23 41
do
  braindance dgm --run full-$s --generations 6 --width 4 --seed $s
done
```

## 무엇이 변하는가

각 부모의 agent.py에는 논문 점수를 계산하는 compute와 자기 소스 문자열, 스킬, 역할 연결을 변경하는 mutate가 들어 있다. 부모의 mutate는 자신이 틀린 개발 문제에서 정답과 오답을 구분하는 특징을 찾는다. 제목 또는 요약에 적용할 토큰, 단어 앞부분, 연속 단어 쌍, 문자 3개 단위 특징과 가중치·길이 보정을 조합한다. 실제 Python 분기를 생성한 뒤 스킬과 메시지 연결을 추가한다. 일부 변이에서는 기존 분기를 삭제하고 그 역할의 입력 연결과 스킬도 제거한다. 문헌 점수 계산 경로에서는 스킬 가중치와 이전 역할의 출력이 사용된다. 실제 제안서 검토에서는 스킬 지침과 그래프가 Codex 호출 및 전달할 이전 검토를 결정한다. 기본 로컬 변이는 이 연산자 집합 안에서 탐색한다.

- 매 세대 첫 부모는 최고점 계보에서, 나머지는 모든 이전 세대에서 점수와 자식 수를 고려해 선택한다. 낮은 점수도 보존한다. 유효성 검사에 실패한 변이는 사유만 기록하고 실행 중인 부모를 바꾸지 않는다.
- runs/실행명/번호/ 아래에 agent.py, skills/*.md, graph.json, bundle.json과 부모 대비 changes.diff를 저장한다. archive.json은 부모, 세대, 해시, 개발 점수, 실패 기록을 담는다. champion.json은 배포 가능한 후보이고 holdout.json은 초기 버전과 선택 버전의 평가 결과다. 예전 후보로 되돌리려면 해당 bundle.json을 --agent에 지정한다.
- 부모가 변경할 수 있는 범위는 연구 에이전트 패키지다. 호스트의 심판, 학술 검색 실행기, 인증, 시스템 설정, 원본 저장소는 수정하지 않는다.

## 실제 연구에서 사용

```bash
braindance discover "VLA overlap on a single mobile HTP" --agent records/example_agent.json --run vla
braindance overnight "VLA overlap on a single mobile HTP" --agent runs/full-17/champion.json --run vla-night --calls 150
```

위 두 명령은 Claude Code와 Codex 로그인이 필요하다. 검색 논문을 자식 소스로 정렬하고, 새 그래프 순서대로 각각 별도 검토를 요청한 뒤 최종 의견을 연구 계획 수정에 반영한다. 별도 심판은 연구 절차나 부모의 점수를 전달받지 않는다. 기존 overnight의 한 실행 안에서는 지정한 코드가 고정되고 상위 프롬프트 탐색만 계속된다. 소스 자체를 진화시키면서 연구 제안까지 채점하려면 다음 모드를 쓴다.

```bash
printf '%s\n' '["VLA inference overlap on mobile HTP","Energy per token on mobile NPUs"]' > topics.json
braindance dgm --engine claude --topics topics.json --generations 1 --width 1 --run live
```

--engine claude는 부모의 초안과 실패 기록, 이전 연구 평가를 Claude에게 주어 compute와 mutate를 포함한 전체 Python 소스와 역할·스킬을 다시 작성하게 한다. --topics는 각 후보와 각 주제에 대해 문헌 검색부터 새 Codex 심판까지 실행한다. 연구 점수 비중은 75%, 개발 검색 점수 비중은 25%다. 후보·주제별 최대 40회 CLI 호출과 1시간, 변이 제안당 별도 Claude 호출 1회가 가능하다. 요금과 시간은 후보와 주제 수에 따라 증가한다. 이 조합은 모의 통합 테스트만 진행했다. 로컬 실험에는 유료 모델을 사용하지 않았다.

## 검증과 격리

리눅스 작업자는 매번 임시 폴더에서 빈 환경과 격리된 Python 인터프리터로 시작한다. seccomp 허용 목록을 적용한 뒤에만 후보 Python을 파싱하고 실행한다. 파일 열기, 소켓, 프로세스 생성은 허용하지 않는다. CPU 4초, 주소 공간 192MiB, 외부 제한 8초다. Python 문법과 메소드 사용도 제한한다. 격리 설정이 실패하면 실행을 거부한다. 각 후보는 개발 과제에서 두 번 실행해 순위가 재현되는지 확인한다. 이 격리는 후보 Python에 적용되며 모델 CLI와 네트워크 검색은 호스트의 고정 실행기가 맡는다. 컨테이너나 가상머신을 생성하지 않는다.

## 6세대 실험 결과

26편의 논문에 직접 작성한 짧은 설명과 질의로 소규모 검색 과제를 구성했다. 후보는 질의와 섞인 문헌 목록만 받는다. 논문 번호는 src/braindance_research/agents/bd_tasks.py에서 https://arxiv.org/abs/ 뒤에 붙이면 된다. 주제 3개에서 마지막 2개씩 총 6개 질의를 평가용으로 분리했다. 개발 질의 20개에서 주제별 평균 역순위(MRR)를 구하고 세 주제를 동일 비중으로 평균했다. 출발점은 제목만 비교한다. 각 시드에서 초기 버전 1개와 자식 24개를 실행했다.

| 시드 | 선택 ID | 개발 1위 적중 | 개발 MRR | 평가 1위 적중 |
|---|---:|---:|---:|---:|
| 초기 | 0 | 11/20 | 0.655 | 2/6 |
| 17 | 24 | 19/20 | 0.979 | 6/6 |
| 23 | 7 | 19/20 | 0.979 | 6/6 |
| 41 | 23 | 19/20 | 0.972 | 5/6 |
| 제목과 요약의 단어 교집합 | 고정 | 16/20 | 0.84 | 6/6 |

[records/evidence.json](../records/evidence.json)에 75개 기록과 단순 비교 결과를 담았다. [records/example_agent.json](../records/example_agent.json)은 첫 시드의 선택 결과다. 계보 0 → 1 → 12 → 24에서 12번은 1번보다 개발 점수가 낮았지만 24번의 부모가 됐다. 검증 중 발견한 템플릿 중복 치환 오류를 수정한 후의 결과다.

질의가 작고 직접 작성한 요약의 어휘와 겹친다. 모든 시드는 같은 평가 세트를 사용했다. 고정 기준선도 6개를 모두 맞혔다. 더 뛰어난 연구 아이디어 생성이나 장기간의 일반화는 확인되지 않았다. --tasks로 별도 JSON을 지정할 수 있다. 주제 이름마다 [논문 ID, 제목, 요약, 질의] 배열을 최소 3개 넣고 마지막 두 질의를 평가용으로 남긴다. 반복 튜닝 후에는 새 평가 자료를 사용한다.
