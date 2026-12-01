# 옥천 취향여행

옥천 관광지와 음식점을 지도에서 살펴보고, 여행 가능 시간에 맞춰 가까운 장소 중심의 코스를 구성하는 Streamlit 앱입니다.

## 포함 데이터

- 한국관광공사 국문 관광정보 서비스 관광지 CSV 51행 (`contentTypeId=12`)
- 한국관광공사 국문 관광정보 서비스 음식점 CSV 37행 (`contentTypeId=39`)
- 충청북도 옥천군 대물림 전통음식 계승업소 CSV 3행

CSV는 `data` 폴더에 들어 있으므로 앱 시작 후 다시 업로드하지 않아도 자동으로 읽힙니다. 최신 데이터로 바꾸려면 같은 파일명을 유지해 CSV를 교체하고 GitHub에 다시 올리면 됩니다.

## GitHub에 올리기

1. GitHub에서 새 저장소를 만듭니다.
2. 이 폴더 안의 `app.py`, `requirements.txt`, `README.md`, `.gitignore`, `data` 폴더를 저장소에 업로드합니다. ZIP 파일 자체가 아니라 ZIP을 풀어 안의 파일을 올리세요.
3. 공개 저장소는 코드와 CSV가 누구나 볼 수 있습니다. 공개가 싫다면 비공개 저장소를 선택하고 Streamlit Community Cloud에 저장소 접근을 연결하세요.

## Streamlit Community Cloud 배포

1. `https://share.streamlit.io`에 접속해 GitHub 계정으로 로그인합니다.
2. **Create app**을 선택하고 방금 만든 저장소와 `main` 브랜치를 고릅니다.
3. 앱 파일 경로에 `app.py`를 입력하고 **Deploy**를 누릅니다.
4. 완료되면 발급된 `*.streamlit.app` 주소를 공유할 수 있습니다.

GitHub에서 파일을 수정하면 Streamlit 앱도 저장소 변경을 반영해 다시 배포됩니다.

## 로컬 실행

```bash
pip install -r requirements.txt
python -m streamlit run app.py
```

## 자동 코스 계산의 범위

자동 코스는 업로드된 장소 좌표의 중앙값을 시작 기준으로 가까운 곳부터 선택합니다. 이동거리는 좌표상 직선거리의 1.3배, 이동 속도는 화면 설정값으로 추정하며 관광지 90분·음식점 60분 체류를 가정합니다. 실제 도로 경로, 교통 상황, 대중교통 시간표, 영업시간은 반영하지 않습니다.

## 데이터 출처

- 공공데이터포털, [한국관광공사_국문 관광정보 서비스_GW](https://www.data.go.kr/data/15101578/openapi.do)
- 충청북도 옥천군, 대물림 전통음식 계승업소 파일데이터 (기준일 2026-06-01)
