# 실험을 반영하는 연구 탐색

## 실행

Linux와 libseccomp, Python 3.10 이상을 사용한다. 원본 ARIS의 설치와 일반 연구 모드는 [DUAL.md](DUAL.md)에 있다. 새 실험 모드는 실행 가능한 가설의 범위를 사전에 정의한다. 이번 기본 실험은 SmolVLA의 한 관측에서 K와 V 재투영을 언제 시작하고 어떤 크기로 나눌지 다룬다.

```bash
python -m pip install '.[lab]'
braindance aris install
python -m bd_compare inputs --restore records/experiment.json
braindance dual --experiment vla --task inputs/task.txt --papers inputs/papers.json \
  --generations 10 --panel 5 --engine claude --inspect-proxy --replicates 40 --confirm --run runs/new
```

새 탐색은 Claude Code와 Codex CLI 인증이 필요하다. 세대마다 Claude가 실험 계획을 만들고 독립 Codex 세션이 심사한다. --engine claude는 에이전트 소스 변경에도 Claude를 사용한다. 기본 local은 부모 에이전트의 변이 함수를 격리 작업자 안에서 실행한다. 검색 순위 코드와 스킬, 역할 그래프가 바뀐다. 실험 실행기와 심사 기준은 변경하지 않는다. 실험 모드는 이산 설정 하나를 세대마다 제안한다. 원본 자유 발상 모드의 다단계 수정은 다음 세대의 새 제안으로 이월한다.

저장된 실험을 모델 호출 없이 재생하려면 저장소 루트에서 다음을 실행한다. restore에는 새 디렉터리 이름을 지정한다.

```bash
python -m bd_compare replay --restore records/experiment.json
braindance dual --experiment vla --task replay/task.txt --papers replay/papers.json \
  --generations 10 --panel 1 --backend codex --exchange --confirm --run replay/train
python -m bd_compare replay
python -m bd_compare replay --report
python -m unittest discover
```

기존 응답과 타이밍을 재사용해 변이와 채택 결정을 재계산한다. 새로운 CPU 측정은 별도 폴더에서 수행한다. 새 비교에는 각 10건의 train/results.json과 control.json이 필요하다. bd_compare는 동일 설정을 합쳐 측정하고 blind.json을 만든다. 분리된 심사자 두 명에게 blind.json과 공통 과제만 전달하고 judge1.json과 judge2.json을 받은 후 --report로 비교한다. 동일 연구 대화에서 만든 가설은 외부 검증이 필요하다.

## 실제 측정기를 연결하는 방법

--experiment에 vla 대신 운영자가 준비한 JSON 경로를 지정한다. 아래 예시는 인터페이스 설명용이다. 실기기 드라이버는 포함하지 않는다.

```json
{
  "runner": "measure_device.py",
  "scope": "phone camera to first applied action",
  "space": {"schedule": ["serial", "overlap", "candidate"]},
  "serial": {"schedule": "serial"},
  "overlap": {"schedule": "overlap"},
  "tolerance": 0.00001
}
```

측정기는 해당 JSON을 기준으로 경로를 해석한 Python 파일이다. 표준 입력에서 plans, tokens, count, seed를 받는다. plans에는 serial, overlap, candidate가 있다. 반환하는 JSON의 scope는 설정과 일치해야 한다. ns는 각 이름에 대응하는 count개 양수 나노초의 배열이고 max_abs는 동일 입력의 기준 출력 대비 최대 절대 오차를 담은 객체다. 예시는 [bd_vla.py](../src/braindance_research/experiments/bd_vla.py)를 참고한다. 시간 제한은 호출당 600초다. Python -I는 운영체제 샌드박스를 제공하지 않는다. 직접 검토한 측정기만 사용하고 모델이 생성한 명령은 실행하지 않는다. 원시 결과와 설정 지문은 실행 폴더에 저장된다. 이는 실제 기기 출처를 인증하지 않는다.

## 선택 규칙

- 기준 시간은 직렬과 단순 중첩 중 더 짧은 p95다. R은 기준 시간을 후보 p95로 나눈 값이다. 출력 오차가 허용 범위를 벗어나면 점수를 0으로 처리한다.
- 참신성 N, 기술 타당성 S, 구현 가능성 F, 보관소 대비 다양성 D의 심사 중앙값이 모두 60점 이상이고 R이 0.95 이상이어야 채택할 수 있다.
- N·S·F의 조화평균을 65%, 0~100으로 제한한 실측 점수 50 + 150 × (R − 1)을 35% 반영한다. 최종 부모 점수는 이 합계 90%와 개발 문헌 검색 MRR 10%다. 채택 자격을 우선하고 동점은 앞선 세대를 택한다. 자격이 있는 후보가 없을 때는 탐색용 부모만 선택한다. 가중치와 기준은 이 프로젝트의 설계 선택이다.
- 다음 세대는 후보별 측정과 반론을 읽는다. --confirm은 탐색을 마친 후 별도 입력에서 두 배의 반복으로 다시 시험한다. 정확성을 유지하고 R이 1보다 큰 후보만 검증을 통과한다. champion.json은 탐색 결과, validated.json은 재검증 결과다. 통과 후보가 없으면 후자는 null이다. 확인 결과는 부모 선택에 다시 넣지 않는다.

## 10세대 실험 기록

[측정값과 심사 원본](../records/experiment.json)에 원시 나노초, 설정, 두 심사자의 의견과 세대별 연구 가설을 담았다. 대조군은 별도 Codex 세션이 원본 ARIS의 idea-discovery, idea-creator, novelty-check를 적용해 10개를 한 번에 제안했다. Braindance는 세대마다 하나씩 제안하고 이전의 실측 결과와 반론을 받았다. 양쪽 모두 논문 8건과 같은 설정 공간을 받았다. 후보 수는 같지만 토큰과 피드백 예산은 다르다. Claude CLI가 없는 환경이라 local 변이와 외부 세션 교환을 사용했다. 탐색용 심사자는 한 세션으로 고정했다. 최종 심사는 세대와 출처를 가린 후보를 별도 세션 둘이 정순과 역순으로 평가했다. 문체에서 출처를 유추할 가능성은 남는다.

여섯 개의 연속된 float32 행렬곱과 tanh로 백본을 대리했다. 각 층의 서로 다른 K와 V를 한 번씩 투영하고 전치해 연속 버퍼에 저장했다. 입력은 매 반복 새로 생성했다. 첫 백본 연산부터 모든 작업의 전치와 동기화가 끝날 때까지 CPU 경과 시간을 쟀다. 워커 풀 생성, 난수 생성과 출력 검증은 제외했다. 실행 순서는 반복마다 섞었다. 각 후보는 워밍업 4회 후 측정했다. 실제 백본 가중치, 카메라, QNN, 전송, 제어 주기와 로봇 성공률은 포함하지 않았다. 과제에서 제시한 비용 0 오라클은 측정하지 않았다.

|세대|부모|역할 수|384토큰 40회 R|탐색 채택|512토큰 80회 R|
|---|---|---:|---:|---|---:|
|g1|g0|3|1.171|예|0.946|
|g2|g1|4|0.976|아니요|—|
|g3|g1|4|1.373|아니요|—|
|g4|g1|4|1.017|아니요|—|
|g5|g1|4|1.224|예|1.161|
|g6|g5|5|1.030|예|0.855|
|g7|g5|5|1.144|예|1.038|
|g8|g5|4|1.165|아니요|—|
|g9|g5|5|0.959|예|1.015|
|g10|g5|5|1.068|아니요|—|

5개가 탐색 기준을 통과했고 5·7·9세대가 512토큰에서 기준선보다 빨랐다. 6세대부터의 부모는 5세대였다. 에이전트의 문헌 검색 코드와 역할이 바뀌었으나 세대에 따라 성능이 일관되게 오르지는 않았다.

최종 비교에는 탈락 후보도 포함했다. 일정이 같은 양쪽 네 쌍과 단순 중첩 기준선의 중복을 제거해 기준선 포함 17개 일정을 257·641·896토큰에서 각 60회 측정했다. 최대 절대 오차는 2.09e-7 이하였다. R은 길이별 p95 비율의 산술평균이다.

|조건|참신성|기술 타당성|휴대폰 구현 가능성|평균 R|최고 R|
|---|---:|---:|---:|---:|---:|
|ARIS|44.20|84.00|75.25|1.040|1.259|
|Braindance|38.45|82.80|75.30|1.043|1.257|

가장 빨랐던 ARIS 5번과 Braindance 8세대는 앞 다섯 층을 2·2·1로 묶어 두 작업자에게 위임하고 마지막 층은 백본 스레드가 직접 처리했다. K와 V를 배치로 곱할지 별도로 곱할지만 달랐다. 최종 비교를 본 후 두 후보와 5·7세대를 뽑아 새 시드로 각 120회 추가 측정했다. 양쪽 최고 후보의 R은 각각 1.252·1.110·1.174와 1.236·1.099·1.235였다. 길이에 따라 순위가 바뀌었다. 추가 측정은 사후 확인이며 우위의 증거로 쓰지 않았다. experiment.json의 repeats 키에서 H는 ARIS 5번, K는 8세대, G는 5세대와 ARIS 9번, J는 7세대다.

5세대의 가설은 입력 배열을 쌓는 복사를 피한다고 설명했지만 CPU 코드에서는 입력이 이미 한 배열에 있다. 두 최종 심사자가 이 문제를 지적해 기술 타당성이 41.5점이었다. 이 사례를 보고 두 가지 검사를 추가했다. 새 탐색의 --inspect-proxy는 내장 측정기 코드를 제안자와 심사자 모두에게 전달한다. 외부 측정기 소스는 전달하지 않는다. bd_compare --report는 외부 N·S·F가 모두 60 이상이고 세 길이 모두 R이 1보다 크며 출력 검사를 통과한 경우만 audited.json에 남긴다. 이 사후 기준을 통과한 후보는 양쪽 모두 없었다. 원래 세대별 점수와 채택 결정은 보존했다.

이 실험에서 새 가설의 범위는 다섯 설정의 조합에 제한됐다. 0.4의 자유 발상과 직접 점수를 비교할 수 없다. 다음 연구에서는 새 메커니즘을 먼저 발굴하고 메커니즘마다 검증 가능한 측정기를 추가해야 한다.
