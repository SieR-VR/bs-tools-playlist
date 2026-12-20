# bs-playlist-generator

[jundoll/bs-ranked-playlist](https://github.com/jundoll/bs-ranked-playlist)의 구조를 참고해 만든
개인용 Beat Saber 랭크 플레이리스트 생성기입니다.

## 원본과의 차이

| 항목 | 원본 | 이 프로젝트 |
|---|---|---|
| 실행 | GitHub Actions, 매일 1회 | **요청 시에만** (Coolify Task 수동 실행). 주기 스케줄 없음 |
| 호스팅 | GitHub Releases | **Cloudflare R2** 버킷 |
| 정렬 | 각 플레이리스트를 랭크일 내림차순 | 각 플레이리스트를 **별 난이도 오름차순** |
| 같은 곡의 여러 난이도 | 리더보드 ID 기준 중복 제거라서 한 플레이리스트에 공존 | 동일하게 유지 |
| 커버 숫자 폰트 | (원본 서체) | **SB Aggro Bold** |

플레이리스트는 별 정수 구간별로 `ranked_star_00.bplist` ~
`ranked_star_14.bplist` 형식으로 생성됩니다. 파일 내부 제목은
`Scoresaber Main Ranked 00 Star` 형식을 사용하며, `MAX_STAR`(기본 16)까지 자동 확장합니다.
맵이 없는 별 구간은 파일을 만들지 않고 건너뜁니다.

## 동작 구조

웹 서버 없이 **대기 전용 컨테이너 + Coolify Task** 구조입니다:

1. 컨테이너는 `sleep infinity`로 떠 있기만 함 (CPU 0, 메모리 수 MB)
2. Coolify Task가 `python -m app.run`을 컨테이너 안에서 실행하면:
   - ScoreSaber API에서 v2로 렐름별(페이지당 100개) 랭크 리더보드를 전부 수집
   - 리더보드 ID 기준 중복 제거 → `int(stars) == ★` 필터 → 별 오름차순 정렬
   - 원본 커버 이미지에서 숫자를 지우고 SB Aggro Bold로 통일된 크기·위치에 재렌더링
   - `.bplist` (JSON, syncURL 포함)을 R2에 업로드
3. 진행 로그는 태스크 실행 기록에 남음

## Coolify 배포

1. 이 저장소를 GitHub에 push (public이어야 Coolify의 Public GitHub 앱으로 배포 가능)
2. Coolify → Project **Home** → **+ New** → **GitHub Repository** (Public GitHub 앱) → 저장소 선택
3. 설정:
   - **Build Pack**: `Dockerfile`
   - 포트/헬스체크 불필요 (웹 서버 없음)
4. **Environment Variables** 탭에서 아래 시크릿 입력 (Secret으로 추가 권장)

### 필수 시크릿

| 이름 | 설명 | 얻는 곳 |
|---|---|---|
| `R2_ACCOUNT_ID` | Cloudflare 계정 ID (32자리 16진수) | Cloudflare 대시보드 우측 하단 **Account ID** |
| `R2_ACCESS_KEY_ID` | R2 API Token의 Access Key ID | R2 → **Manage API Tokens** → Create API token (Object Read & Write) |
| `R2_SECRET_ACCESS_KEY` | R2 API Token의 Secret Access Key | 위 토큰 생성 시 일회성 표시 |
| `R2_BUCKET` | 업로드 대상 버킷 이름 | R2에서 미리 생성 |
| `R2_PUBLIC_BASE_URL` | 플레이리스트 공개 URL 기준 | 아래 "R2 공개 설정" 참고 |

### R2 공개 설정 (Beat Saber가 URL로 받아가려면 필수)

R2 버킷의 **Settings** 탭에서 둘 중 하나를 활성화하고 그 주소를 `R2_PUBLIC_BASE_URL`로 입력:

- **Public Access → r2.dev subdomain** — 간단하지만 개발/테스트용, 속도 제한 있음
  → `https://pub-xxxxxxxxxxxxxxxx.r2.dev`
- **Custom Domain** — 버킷에 도메인 연결 (권장)
  → `https://playlists.내도메인.com`

`R2_KEY_PREFIX`(기본 `playlists/`)로 버킷 내 저장 경로를 바꿀 수 있고, 빈 문자열이면 루트에 저장됨.

### 수동 갱신과 저장소

Coolify에서 호스트의 `/home/<user>/playlists/data`를 컨테이너의 `/data`에 읽기·쓰기로 마운트한다.
컨테이너는 계속 대기하며 캐시는 만료되지 않는다. 로컬 기본 경로는 `out/cache`이며
`PLAYLIST_DATA_DIR`로 변경할 수 있다. 같은 IP에서 작업을 동시에 실행하지 않는다.

| 이벤트 | 명령 |
|---|---|
| 최초 실행, 신규 랭크 배치, 양쪽 글로벌 리웨이트 | `python -m app.run` |
| PPv3 글로벌 리웨이트 | `python -m app.run --realm ppv3` |
| Main만 갱신 | `python -m app.run --realm main` |
| 마지막 스냅샷으로 재발행 | `python -m app.run --cached` |

Main의 월별 리웨이트를 포함하기 위해 랭크 배치마다 두 렐름을 전수 조회한다.
각 렐름은 검증 후 개별 저장·발행한다. 캐시가 없는 첫 실행에는 --cached를 사용할 수 없다.
Main은 기존 파일명을 유지하고 PPv3는 파일명에 `ppv3_`를 붙인다.
전환 시 API의 렐름 ID를 확인하고 `MAIN_REALM_ID`(기본 1)를 새 ID로 지정해
`--realm main`으로 갱신한다. `PPV3_REALM_ID` 기본값은 2다.

### 실행(요청) 방법 — Coolify Task

배포된 앱의 **Tasks** 탭에서 Task를 하나 만듭니다:

- **Name**: 아무거나 (예: `generate`)
- **Schedule (cron)**: `0 0 29 2 *` — 2월 29일(윤년)에만 존재하는 날이므로 자동 실행은 4년에 한 번(다음 2028-02-29), 사실상 수동 전용
  - 참고: 존재하지 않는 날짜(예: `0 0 31 2 *`)는 Coolify가 "다음 실행일을 계산할 수 없다"며 유효하지 않은 식으로 거부함
- **Command**: `python -m app.run`

이후 실행이 필요할 때마다 Task 목록의 **Run now(지금 실행)** 버튼을 누르면 됩니다.
실행 로그·결과는 Task의 실행 기록(Executions)에서 확인 가능하며, 자동 실행은 윤년 2/29 외에는 없습니다.

완전한 자동 실행 제로를 원하면 Task 대신 앱 메뉴의 **Execute Command**(일회성 명령 실행)로
`python -m app.run`을 직접 실행하는 방법도 있습니다 (실행 기록은 Task 쪽이 더 잘 남음).

## 로컬 실행

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m app.run --out out --max-star 7   # R2 없이 로컬 파일로 테스트
.venv\Scripts\python -m app.run                          # 실제 실행 (R2 환경변수 필요)
```

## Cloudflare Pages

Root directory `website`, build command `npm run build`, output `dist`. Pages Functions의 `/ranked/` 경로에서 R2 공개 파일을 읽는다.

- [x] 웹사이트에서 랭크 배치 플레이리스트를 입력받아 선택한 렐름의 모든 랭크 Standard 난이도로 확장한다. 해시 중복을 제거하고 별점순으로 정렬해 커버와 작성자를 유지한 새 파일을 제공한다. 원본 syncURL은 제거한다.

## 크레딧

- [jundoll/bs-ranked-playlist](https://github.com/jundoll/bs-ranked-playlist) (MIT) — 플레이리스트 구성 로직과 커버 플레이트 디자인/템플릿 원형
- [ScoreSaber](https://scoresaber.com) — 랭크 데이터 (API)
- SB Aggro Bold © 산돌컴퍼니 — [눈누](https://noonnu.cc) 무료 배포본 사용 (`assets/FONT_LICENSE.md` 참고)
