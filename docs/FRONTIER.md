# 연구 질문 진화와 실패 재사용

## 무엇이 바뀌었나

같은 코드를 더 빠르게 만드는 동안 연구 문제가 굳어지는 현상을 줄이기 위해 세 가지 기능을 추가했다. 두 계보에서 매 세대 검색 에이전트의 코드, 스킬, 역할 그래프가 함께 변한다. v0.10의 정체 판정과 형제 비교, 격리 측정, 기능 제거 실험은 유지한다.

- **Problem Evolution** — 작성자는 이전 질문, 측정값과 별개로 검증할 질문, 반증 조건, 입력 변환 함수, 목표를 제출한다. 목표는 기준 대비 중앙 속도비, p95 속도비, 기능 제거군보다 빨랐던 입력 비율 중 하나다. 변환한 입력을 기준 함수와 부모, 자식 ON/OFF에 각각 넣는다. 동일한 질문과 구문 트리가 같은 변환, 개발 입력 전체에서 기준 출력에 영향을 주지 않는 변환은 거부한다. 공통 계산의 입출력 계약과 정답 함수는 고정한다. 모델과 과제 자체를 임의로 교체하는 수준의 진화는 지원하지 않는다.
- **Novelty Search** — 자식 코드의 구문 트리에서 부모·자식 노드 유형 쌍을 추출한다. 이 집합의 Jaccard 거리 65%와 기준·제거군·부모 대비 속도비 및 승률의 정규화된 평균 절대 차이 35%를 합친다. 앞선 같은 계보 후보 중 가까운 세 개까지의 평균 거리로 순위를 매긴다. 거리 상위 네 개를 속도와 관계없이 다음 질문에 전달한다. 이 거리는 검색에만 사용하고 논문 참신성은 따로 심사한다.
- **Stepping Stones** — 공통 개발 입력에서 기여 조건을 통과하지 못한 후보 중 아직 재사용하지 않은 가장 먼 후보를 고른다. 탈락한 형제도 포함한다. 다음 작성자는 실패 후보 ID와 측정에서 얻은 교훈을 남긴다. 형제 둘은 같은 근거를 받는다. ID 검사는 인용을 확인한다. 새 발상이 실제로 어느 정도 영향을 받았는지는 별도 해석이 필요하다.

교차 자식은 [v0.10 조건](ADAPTIVE.md)을 모두 통과한 뒤 독립 자식 이상의 탐색 거리를 보이거나, 새 입력에서 자기 공통 입력보다 선택한 목표가 개선돼야 선발된다. 별도 시험 데이터와 최종 외부 심사는 다음 세대에 전달하지 않는다.

## 실행 방법

Python 3.10 이상, Linux, libseccomp를 사용한다. 일반 CLI 실행은 작성에 Claude Code, 평가에 독립 Codex CLI를 호출하며 모델 비용이 발생할 수 있다. 이번 비교는 Codex 외부 세션과 원본 ARIS 스킬 문서를 사용했다.

```bash
python -m pip install .
braindance aris install
python -c 'import json,pathlib; c=json.load(open("records/adaptive_trial.json"))["vla"]["config"]; pathlib.Path("task.txt").write_text(c["task"]); pathlib.Path("papers.json").write_text(json.dumps(c["papers"]))'
for arm in aris frontier; do
  braindance frontier --topic vla --task task.txt --papers papers.json --arm "$arm" --run "vla-$arm"
done
for arm in aris adaptive frontier; do
  braindance frontier --topic sensor --arm "$arm" --run "sensor-$arm"
done
braindance frontier --topic vla --run vla-judge --aris vla-aris/results.json --adaptive records/adaptive_trial.json --frontier vla-frontier/results.json
braindance frontier --topic sensor --run sensor-judge --aris sensor-aris/results.json --adaptive sensor-adaptive/results.json --frontier sensor-frontier/results.json
python -m bd_frontier vla-judge/key.json vla vla-shift
python -m bd_frontier sensor-judge/key.json sensor sensor-shift
```

각 명령에 `--exchange`를 붙이면 모델 호출을 파일로 교환한다. 종료 코드 2이면 Pending에 표시된 요청의 prompt를 해당 세션에 주고 .request를 제거한 경로에 JSON 응답을 원자적으로 저장한다. 같은 명령을 다시 실행한다. 여러 응답을 동시에 처리할 수 있다. 기본 CLI는 순차 실행한다. 한 실행에서 과제나 부모 파일을 바꾸지 않는다. 원시 시간과 후보별 코드, 변이 이력은 실행 디렉터리에 남는다. 판정표는 comparison.json에 저장된다. 코드 검토 이후 bd_frontier.report로 검증 결과를 합친다.

## 비교 설계

NPU VLA의 두 계보는 정수 가중 관절 명령과 영상 보간·패치 투영이다. 새 주제는 저전력 기계 진동 센서의 파형 검색과 변화점 검출이다. 각 주제에서 방법당 두 과제에 열 개씩 총 20개를 심사한다. v0.11 및 센서 v0.10은 각 계보에서 부모·자식 연결을 열 번 만들었다. VLA v0.10은 이전 20개를 재심사했다. ARIS는 원본 idea-creator 문서를 읽고 중복 방지를 위해 이전 제목만 받은 상태에서 과제당 독립 제안 10개를 생성했다. 전체 ARIS 자동 문헌 검색·논문 작성 워크플로는 비교 범위에서 제외했다.

- 공통 입력은 개발 24개, 별도 시험 48개, 경계 사례 48개다. ON과 OFF가 정수 기준 결과와 일치하는지 확인한다. v0.11은 자체 생성 조건도 별개로 24개와 48개를 측정한다. 실행 시간은 격리한 CPU Python 코드 기준이다.
- 추가 공통 입력은 방법당 후보별 48개다. 두 위치로의 주의 집중, 부분 중복 영상과 희소 계수, 진동 파형의 부분 반복 및 충격, 드리프트 조건을 적용한다. 이 평가에서는 모든 후보의 활성 코드와 기준을 같은 환경에서 다시 비교한다. 생성 측정값과 섞어서 속도비를 집계하지 않는다.
- 방법과 세대 표기를 숨기고 세 방법의 후보를 섞은 뒤 외부 심사자 두 명에게 여섯 개 단위로 역순과 정순으로 제시한다. 제목, 메커니즘, 가정, 인접 연구를 보고 참신성 N과 대상 기기 구현 가능성 F를 100점 만점으로 채점한다. VLA 고정 문헌 8건, 센서 자료 3건과 심사자의 배경 지식에 한정된다. 점수는 선행연구 부재의 증명이 아니다.
- 수치 기준은 개발·별도 시험 모두에서 OFF/ON 시간비 1.03 이상, 과반 승리, 부모보다 빠르고 부모 p95 악화 없음이다. ARIS의 부모 자리는 최초 기준 함수다. 추가 코드 심사자는 이 조건을 통과한 후보와 v0.11 전부에서 기능 제거의 타당성을 검토한다. verified는 공통 입력의 정답과 수치 및 코드 검토를 통과한 건수다. qualified는 추가로 N과 F가 각각 60점 이상이며 개발·별도 시험·추가 공통 입력에서 모두 기준보다 빠르고 p95가 악화되지 않은 건수다.

## 10세대 결과

| 주제 | 방식 | N | F | N·F 모두 60 이상 | 공통 기여 검증 | 추가 입력 속도비 중앙값 |
|---|---|---:|---:|---:|---:|---:|
| VLA | ARIS 스킬 | 50.950 | 57.400 | 2 | 1 | 0.668× |
| VLA | v0.10 | 47.075 | 67.400 | 1 | 5 | 1.314× |
| VLA | v0.11 | 41.425 | 66.450 | 0 | 2 | 1.259× |
| 진동 | ARIS 스킬 | 43.650 | 68.025 | 0 | 2 | 1.715× |
| 진동 | v0.10 | 37.775 | 79.275 | 0 | 5 | 2.654× |
| 진동 | v0.11 | 44.225 | 79.050 | 1 | 3 | 3.311× |

모든 행의 분모는 20개다. 모든 후보가 추가 입력까지 정답을 통과했다. 종합 통과는 0개였다. v0.10 VLA 영상 2세대(R033)는 이번 코드 심사에서 통과했지만 앞선 심사에서는 열 병합과 내적 전개가 같이 바뀌었다는 이유로 제외됐다. 기존 배제까지 적용하면 5개에서 4개로 줄어든다. 두 평가의 원본을 모두 남겼다.

두 심사자 모두 VLA에서 v0.11의 N이 v0.10과 ARIS보다 낮다고 봤다. 진동 센서에서 두 심사자 모두 v0.10 대비 N 개선을 확인했다. ARIS 대비 차이는 각각 +1.25점과 −0.10점이었다. 이번 실행에서 VLA의 추가 검증은 v0.10이, 새로운 센서 질문 탐색은 v0.11이 더 유망했다. 알고리즘별 생성 비용과 세션이 다르고 계보 내 후보가 서로 의존한다. 각 주제 1회 실행으로 세 기능의 인과적 기여나 주제 성숙도의 효과를 분리할 수 없다.

### 조건 의존성

- 선발 후보 40개 중 33개가 이전 실패를 인용했고 6개가 탈락한 교차 후보를 사용했다. 별도 입력까지 자체 설계한 조건의 기여 수치가 재현된 경우는 VLA 11개, 센서 16개다. 이 가운데 각각 9개와 13개는 공통 기여 검증을 통과하지 못했다. 자체 조건의 통과는 대조군 코드 검토 전 수치다.
- 진동 파형 검색 9세대는 N 60.5, F 74였다. 거리 상한이 낮아질 때만 평균 차이를 검사하는 기능이 자체 조건에서 1.065배, 공통 시험에서는 0.953배였다. 해당 데이터 분포의 빈도를 알아야 실제 도입 가치를 판단할 수 있다.
- 교차 후보 9개 중 VLA 영상 8세대(R032)만 선발됐다. 열 단위로 보간값을 공유해 16채널에 동시 누산하는 코드의 원래 OFF 경로는 경계 병합까지 바꿨다. 병합을 양쪽 모두 없앤 사후 실험에서 OFF/ON은 별도 시험 1.0394배, 추가 입력 1.1182배였다. 수정 전 1.0922배를 단독 효과로 인정하지 않았다. 수정 코드는 posthoc에 남겼다. 활성값 재사용 자체는 [Eyeriss](https://research.nvidia.com/publication/2016-06_eyeriss-spatial-architecture-energy-efficient-dataflow-convolutional-neural) 등 선행 사례와 구분해야 한다.
- 실제 HTP, MCU, 로봇 성공률은 측정하지 않았다. 테스트용 센서 입력도 실제 기계에서 채집한 파형이 아니다.

[비교 기록](../records/frontier_trial.json)은 두 심사의 원문, 제안 코드, 질문과 변환 함수, 공통 측정과 탈락 형제를 담는다. 모델 호출 없이 새 경로에서 추가 입력을 재검사하려면 `python -m bd_frontier records/frontier_trial.json vla replay-vla` 또는 `python -m bd_frontier records/frontier_trial.json sensor replay-sensor`를 실행한다. 새 측정 시간은 달라질 수 있다.
