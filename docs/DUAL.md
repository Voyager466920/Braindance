# ARIS와 두 가지 진화 과정

## 원본 워크플로

[ARIS 원본](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep/tree/cc50a8d9471dc39dbda1c6487ffcb65deeda3e96)의 전체 트리를 SHA-256으로 확인한 후 사용자 캐시에 설치한다. MIT 라이선스, 도구, MCP 서버, 설정 안내, 원본 스킬과 플러그인 설정이 포함된다. 최신 보안 패치를 적용한 Python 3.10 이상을 사용한다.

```bash
python -m pip install .
braindance aris install
braindance aris list --backend codex
braindance aris run research-lit "SmolVLA action expert"
braindance aris run novelty-check "your concrete claim" --backend codex
braindance aris run idea-discovery "VLA overlap on Qualcomm HTP"
braindance aris run research-review "review the current project"
```

Claude는 프로젝트에서 원본 플러그인을 로드한다. 첫 실행 시 원본 안내에 따라 /aris:setup을 사용한다. Codex에는 SKILL.md 절대 경로와 원본 참조 지시를 전달한다. 전체 트리는 `braindance aris path`에서 직접 사용할 수 있다. 설치된 트리를 수정하지 않고 유지한다. 오프라인 설치는 `braindance aris install --archive aris.tar.gz`를 사용한다. 기존 폴더는 구조만 검사한다. 각 스킬에 필요한 계정, 검색 서비스, LaTeX, MCP, GPU 등은 별도로 갖춰야 한다. doctor는 CLI 위치와 파일 수만 확인한다.

## 밤새 탐색하기

Linux와 인증된 Claude Code, Codex CLI를 사용한다. 연구 질문과 제약을 task.txt에 작성한다. --query에 쓴 검색어는 공개 검색 서비스에 전송된다. 비공개 연구 자료를 쓰는 경우 --papers로 검색을 대체하고 모델로 전송할 자료를 먼저 확인한다.

```bash
echo 'Overlap SmolVLA work on one HTP without stale frames. Include counterexamples and a zero-cost oracle.' > task.txt
braindance dual --task task.txt --query 'SmolVLA inference' --query 'VLA latency' --run runs/night --generations 8 --panel 5 --engine claude
cat runs/night/morning.md
```

- --papers papers.json은 title, abstract, url 문자열이 있는 객체의 배열을 받는다. 검색은 최초 한 번 수행하며 세대 간 문헌 집합은 고정한다. 최종 후보는 원본 novelty-check에서 더 넓게 조사한다.
- 기본 local은 부모 코드가 검색 실패 사례를 바탕으로 Python 분기와 스킬, 역할 연결을 바꾼다. claude는 여기에 이전 연구 심사와 코드 초안을 전달해 실행 코드와 변이 함수까지 다시 작성할 수 있다. 변이와 순위 계산은 매번 분리된 Linux 작업자에서 실행한다. [격리 범위와 한계](EVOLUTION.md)를 참조한다. 평가기와 실행기는 고정한다.
- 원본 idea-creator 지침 중 한 관점을 세대별로 사용한다. --backend는 지침 판본을 고른다. 실제 자동 생성과 수정은 Claude가, 심사는 별도 임시 Codex 프로세스들이 담당한다. 전체 ARIS 절차가 필요한 경우 aris run을 쓴다.
- [DGM](https://arxiv.org/abs/2505.22954)에서 가져온 부모 선택은 보관된 모든 세대 중 개발 문헌 검색 MRR 30%와 채택 아이디어 점수 70%의 합이 가장 높은 에이전트를 고른다. 정답 문헌의 순위 역수를 평균한 값이 MRR이다. 비율은 이 프로젝트의 설계 선택이다. 순위와 역할 그래프는 다음 제안의 입력이 된다.
- [IDEAgent](https://arxiv.org/abs/2607.22375)에서 가져온 절차는 문제, 메커니즘, 차별점, 가정, 효과를 비교한다. 활성 후보, 과거 채택본, 수리 대기, 탈락 이유를 분리한다. 심사자별로 참신성 N, 명확성 C, 가능성 F, 타당성 S, 다양성 D를 한 번에 평가한다. S를 100점으로 환산하고 N·S·C가 각각 60 이상인지 확인한다. 새 계열은 D도 60 이상이어야 한다. S 원점수 3/9 이하인 심사가 하나라도 있으면 보류하고 세 개 이상이면 기각한다. 후보 점수는 0.7N + 0.2S + 0.1C다. F는 동점 판단에 쓴다. 각 계열은 수리 한 번과 개선 한 번까지 허용한다. 개선본은 순서를 뒤집은 두 비교에서 모두 이겨야 교체한다. 논문과 동일한 실험을 재현한 것은 아니다.
- 세대당 제안은 최대 세 번, 심사는 최대 3 × panel + 2회, claude 변이는 추가 한 번이다. 과금과 사용량을 확인한다. 같은 인자와 실행 폴더로 재개하거나 세대 수를 늘린다. 한 번에 한 프로세스만 허용한다. 응답으로 잘못된 JSON이 저장되면 해당 파일을 검토하고 잘못된 응답만 별도 보관한 후 재개한다. --exchange는 외부 세션이 *.request.json을 읽고 대응하는 *.json을 작성할 때까지 종료 코드 2로 멈춘다. 모델 없는 재생에는 local을 사용한다.
- 결과는 morning.md, archive.json, champion.json과 세대별 agent.py, skills, graph.json, changes.diff로 남는다. 실제 기기 실험, 논문 게재 판단과 자동 배포는 수행하지 않는다.

## NPU·VLA 실험

동일 관측, 단일 HTP 그래프, 카메라부터 첫 동작 적용까지 p95를 목표로 했다. [records/trial.json](../records/trial.json)에 질문과 문헌, 원본 대조군 기록, 세대별 응답, 블라인드 해제 키와 개별 평가를 수록했다. 원본 설치 후 저장소 루트에서 `python -m unittest discover`를 실행하면 외부 모델 호출 없이 세 세대의 코드를 다시 변이시키고 보관소 해시를 대조한다.

|세대|부모|역할 수|개발 MRR|아이디어 점수 변화|종합|
|---|---|---:|---:|---|---:|
|1|초기|3|0.903|72.16 → 77.98|0.817|
|2|1|4|0.829|73.26 → 79.98|0.809|
|3|1|3|0.631|61.53 → 수리 74.46 → 78.58|0.739|

모든 세대에서 코드와 역할이 달라졌고 첫 번째 검색 문헌은 RTC로 같았다. 아이디어 수정 과정에서 내부 점수는 올랐다. 에이전트 종합 점수는 첫 세대가 가장 높았다.

|블라인드 후보|출처|참신성|기술 타당성|구현 가능성|
|---|---|---:|---:|---:|
|A 교차층 KV 재투영 선행|ARIS|60.5|93|76.5|
|B 늦은 카메라 경계 이관과 복제|3세대|55.5|56.5|46|
|C 마지막 블록 첫 동작 우선|1세대|83.5|83.5|46|
|D RoPE 공통 이동을 활용한 suffix 선계산|2세대|77.5|82|35.5|
|E 도착 시차 기반 카메라 배치|ARIS|43|91.5|84|
|F FFN부터 교차층까지 행 분할|ARIS|65|91|52|
|ARIS 평균| |56.2|91.8|70.8|
|Braindance 평균| |72.2|74.0|42.5|

먼저 C에서 마지막 전체 K,V가 준비된 직후 첫 동작을 비용 없이 전달해도 실제 제어 틱이 앞당겨지는지 확인한다. 이 상한이 작으면 중단한다. D는 입력 마스크에서 길이를 즉시 알 수 있으면 기각한다. B는 단순 이관과의 차이를 보여야 한다. 실측 우선순위는 A와 E도 높다.

실험은 Claude CLI가 없는 환경에서 수행했다. ARIS는 별도 Codex 세션이 원본 idea-discovery, idea-creator, novelty-check로 범위를 좁혀 실행했다. Braindance는 local과 Codex 판본, 외부 JSON 교환으로 진행했다. 주 세션이 제안하고 외부 심사 세션 하나가 7개 버전을 평가했으며 다른 두 세션이 순서 교환 비교를 했다. 최종 비교는 새 세션 둘이 익명 후보 6개를 정순과 역순으로 평가했다. 같은 모델 계열이며 토큰과 수정 예산은 일치하지 않는다. 전체 원본 승인 절차, 5인 패널, Claude 무인 실행, 실제 HTP 속도와 성공률은 검증하지 않았다. 한 주제의 탐색 결과로 일반적인 우위나 세계 최초를 판단할 수 없다.

CPU 합성 입력 100건에서 첫 행 분리와 RoPE 공통 이동의 float64 최대 절대차는 각각 5.55e-16과 1.83e-14였다. 실제 모델의 저정밀 일치성은 별도 검증 대상이다.
