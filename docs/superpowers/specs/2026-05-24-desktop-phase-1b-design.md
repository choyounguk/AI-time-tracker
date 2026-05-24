# Desktop Phase 1b — GUI 디자인 스펙

**작성일**: 2026-05-24
**상태**: 디자인 확정, 구현 계획 작성 직전
**이전 단계**: [Phase 1a 디자인](2026-05-21-desktop-phase-1a-design.md) (헤드리스 트래커 — 완료)
**다음 단계**: Phase 2 (Free/Pro 플랜, 결제), Phase 3 (Supabase 세션 동기화) — 본 스펙 범위 외

## 1. 목적과 범위

Phase 1a에서 만든 헤드리스 트래커(`desktop/src/desktop/`)에 PySide6 GUI를 얹어, 사용자가 CLI 없이 데스크탑 앱으로 자기 시간을 추적·확인할 수 있게 한다.

**Phase 1b에 포함되는 것**:
- PySide6 메인 윈도우 + 트레이 + Splash + 로그인 대기 창
- 오늘 누적 시간 실시간 표시
- GUI 기반 앱 등록 (활성 창 감지 방식)
- 라이트/다크 테마
- Windows 자동 실행 토글
- 일시정지/재개
- Google OAuth 로그인 필수 (브라우저-loopback 패턴, 기존 웹 /auth 페이지 재사용)
- 토큰을 Windows Credential Manager(`keyring`)에 저장 + 자동 갱신

**Phase 1b에 포함되지 않는 것**:
- Free/Pro 플랜 분기 및 결제 (Phase 2)
- 세션 데이터의 Supabase 동기화 / 웹 대시보드 뷰어 (Phase 3)
- 주간 차트, 세션 드릴다운, 기간 선택 리포트 (필요 시 별도 단계)
- 닉네임 편집 UI (필요해질 때 추가)
- 시간제 일시정지(15분/1시간 등) — 무기한 일시정지만 지원, 필요 시 확장

## 2. 사용자 시나리오 (요약)

- 사용자는 데스크탑 앱을 켜놓고 평소처럼 컴퓨터를 사용한다. 앱은 트레이에 조용히 있고 등록된 앱이 활성화될 때마다 시간을 기록한다.
- 가끔 트레이 아이콘을 클릭하거나 메인 윈도우를 열어 "오늘 얼마나 썼지?"를 확인한다.
- 사적인 시간엔 트레이 메뉴에서 일시정지한다. (트레이 아이콘이 회색이 되어 잊지 않게 함)
- 새 앱을 추적 대상에 추가하고 싶으면 메인 윈도우 → "앱 추가" 탭을 열고, 추적하고 싶은 앱의 창을 띄우면 후보 리스트에 나타난다. 체크해서 등록.

## 3. 아키텍처

### 3.1 폴더 구조

기존 `desktop/src/desktop/` 아래 새 `gui/` 서브패키지를 추가한다.

```
desktop/src/desktop/
├── (기존) db.py, repositories.py, tracker.py, windows_api.py, cli.py, migrations/
└── gui/
    ├── __init__.py
    ├── app.py              # QApplication 부트, 인증 게이트, 전체 wiring
    ├── auth.py             # OAuth 콜백 서버 + keyring 토큰 저장/갱신
    ├── splash_window.py    # 앱 실행 직후 화면 (로고 + 시작하기)
    ├── login_waiting.py    # 브라우저 로그인 진행 중 표시 창
    ├── tracker_worker.py   # QThread: 기존 Tracker 래핑
    ├── main_window.py      # QTabWidget 컨테이너
    ├── tabs/
    │   ├── today_tab.py
    │   ├── add_app_tab.py
    │   └── settings_tab.py # 내부적으로 사이드바 + 우측 패널 구조
    ├── tray.py             # QSystemTrayIcon + 메뉴
    ├── autostart.py        # HKCU\...\Run 레지스트리 토글
    ├── theme.py            # light.qss / dark.qss 로드·적용
    ├── settings_store.py   # %APPDATA%\TimeTracker\settings.json 읽기/쓰기
    ├── fonts/
    │   └── TitanOne-Regular.ttf    # 브랜드 폰트 번들
    └── resources/
        ├── icon_active.png
        └── icon_paused.png
```

### 3.2 스레드 모델

- **메인(GUI) 스레드** — Qt 이벤트 루프, 모든 위젯·트레이 조작
- **트래커 스레드** — `tracker_worker.py`의 `QThread`. 내부에서 기존 `Tracker` 폴링 루프 실행. 각자 자기 SQLite connection 보유.
- **콜백 서버 스레드** — 로그인 진행 중에만 임시로 띄우는 `http.server` 스레드. 토큰 받으면 종료.
- **통신**: 트래커 → GUI는 Qt signal (`tick`, `app_changed`, `session_recorded`). GUI → 트래커는 thread-safe 플래그(`paused`, `stop_requested`).

### 3.3 새 의존성

`desktop/pyproject.toml`에 추가:
- `PySide6>=6.6` — GUI 프레임워크
- `supabase>=2.0` — Auth 클라이언트 (토큰 갱신, 프로필 fetch)
- `keyring>=24.0` — Windows Credential Manager 접근

### 3.4 기존 코드 수정 범위 (최소)

- `tracker.py` — 외부 일시정지/종료 시그널 지원 추가 (`Tracker.pause()`, `Tracker.resume()`, `Tracker.stop()`). 현재는 Ctrl+C로만 멈춤.
- `cli.py` — `gui` 서브커맨드 추가 (`uv run python -m desktop.cli gui`).
- `repositories.py`, `db.py`, `windows_api.py`, `migrations/` — 변경 없음.

## 4. UI 디자인

### 4.1 디자인 톤
- 라이트 베이스(#fff / #fafafa), 옅은 보더(#f0f0f0), 넉넉한 여백, 둥근 모서리. 모던 미니멀.
- **액센트**: 인디고 `#5a6fd8` — 현재 활성 앱 시간, 체크박스 선택, 라디오, 토글, 아바타.
- **브랜드 폰트**: Titan One (웹 Navbar와 동일). 번들 ttf, `QFontDatabase.addApplicationFont()`로 로드.
- **본문 폰트**: 시스템 UI (Segoe UI 기본).
- 두 테마(light/dark)는 같은 액센트 색을 공유.

### 4.2 메인 윈도우
- 540×480 고정 크기, 리사이즈 불가, 화면 중앙 시작.
- 3개 탭: **오늘 / 앱 추가 / 설정**.
- **X(닫기) 동작**: 트레이로 hide. 추적 유지. 실제 종료는 트레이 메뉴 "종료"로만.

### 4.3 Splash 윈도우 (앱 실행 직후)
- 토큰이 없을 때만 표시.
- 내용: Titan One "AI Time Tracker" 텍스트 + "시작하기" 버튼.
- "시작하기" 누른 다음의 흐름은 §5의 인증 흐름으로 이어짐.

### 4.4 로그인 대기 창 (별도 컴포넌트)
- Titan One 소형 텍스트 + 스피너 + "브라우저에서 로그인을 진행해주세요" + "브라우저 다시 열기" / "취소" 버튼.
- 브라우저가 닫혔거나 사용자가 잃어버렸을 때 "브라우저 다시 열기"로 같은 URL 재오픈.
- "취소" 시 콜백 서버 닫고 Splash로 복귀.
- 토큰 수신 성공 시 자동 닫힘 → 메인 윈도우 + 트레이 + 트래커 시작.

### 4.5 "오늘" 탭 (디폴트)

```
인사말: "○○님, 반갑습니다."
날짜 + "● 추적 중" (일시정지 중이면 "⏸ 일시정지됨")
─────────
앱 행 N개 (아이콘 + 프로세스명 + 누적 시간)
  현재 활성 앱은 시간이 인디고 색
─────────
합계 / 등록된 앱 수
```
- 트래커의 `tick` 신호로 1초마다 갱신.
- 인사말 닉네임: `user_metadata.full_name` (없으면 email 앞부분). 15자 초과 시 14자 + "…" 트렁케이트.
- 등록된 앱이 0개일 때: "추적할 앱을 추가해주세요 → [앱 추가 탭으로]" 빈 상태 메시지.

### 4.6 "앱 추가" 탭

- 상단 안내: "추적할 앱의 창을 띄우거나 클릭해주세요. 감지된 앱이 아래에 표시됩니다."
- 탭이 활성일 동안 500ms 간격으로 `get_active_window()` 폴링.
- 새 프로세스를 위에서부터 누적. 탭을 벗어나면 리스트 비움.
- 이미 등록된 앱은 회색·비활성·체크 표시. 신규 후보만 체크 가능.
- 하단 "선택한 앱 등록 (N)" 버튼. 누르면 `repositories.add_app()` 호출 → 토스트 "N개 등록됨" → 오늘 탭으로 자동 이동.

### 4.7 "설정" 탭 — 사이드바 + 우측 패널 구조

**사이드바 (155~170px, 좌측)**: 위에서부터 **프로필 / 화면 / 기능 / 등록된 앱 / (구분선) / 로그아웃**.

**우측 패널 하단 고정 푸터** (어느 섹션을 보든 동일):
- 좌: `📁 %APPDATA%\TimeTracker\tracker.db · [열기]`
- 우: `v0.2.0`

#### 4.7.1 프로필
- 카드: 아바타(이니셜 또는 Google 프로필 이미지) + 닉네임 + 이메일.

#### 4.7.2 화면
- 카드 라디오 2개: **Light** (디폴트) / **Dark**.
- 선택 즉시 모든 위젯에 반영. `settings.json`에 영속화.

#### 4.7.3 기능
- 토글: "Windows 시작 시 자동 실행" + 보조설명 "컴퓨터 켜질 때 트레이로 자동 진입".
- 켜기 → `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`에 우리 실행 파일 경로 등록.
- 끄기 → 같은 자리에서 제거.

#### 4.7.4 등록된 앱
- 활성 상태(`is_active=1`)인 앱 리스트 + 각 행 "제거" 버튼.
- "제거" 클릭 → `is_active = 0` 소프트 삭제 (과거 세션 보존).

#### 4.7.5 로그아웃 (사이드바 마지막 항목, 별도 패널 없음)
- 클릭 시 확인 다이얼로그 → keyring 토큰 삭제 → 트래커 stop → 메인 윈도우/트레이 정리 → Splash로 복귀.

### 4.8 트레이

- 아이콘: 정상=인디고/컬러, 일시정지=회색.
- **좌클릭**: 메인 윈도우 토글 (열려있으면 hide).
- **우클릭 메뉴**:
  - "오늘 보기"
  - "일시정지" ↔ "재개" (상태에 따라 라벨 토글)
  - 구분선
  - "종료"

## 5. 인증 흐름

### 5.1 흐름 다이어그램

```
[NoToken]
   │
   │ Splash "시작하기" 클릭
   ▼
[CallbackServerStarted + BrowserOpened]
   │
   │ 사용자가 브라우저에서 Google 로그인
   │ 웹 /auth/callback이 desktop 모드를 감지해 토큰을 localhost:53682/callback 으로 redirect
   ▼
[TokenReceived]
   │
   │ keyring에 저장, 콜백 서버 종료
   ▼
[Authenticated] ──▶ 메인 윈도우 + 트레이 + 트래커 시작

(타임아웃 5분 / 사용자 "취소" / 콜백 검증 실패 → [NoToken]로 복귀, Splash 표시)
```

### 5.2 데스크탑 콜백 서버
- 기술: `stdlib http.server.HTTPServer` + `threading.Thread`.
- 고정 포트: **53682**.
- 단일 라우트: `GET /callback?access_token=...&refresh_token=...&expires_at=...`.
- 응답: HTML "✓ 로그인 완료. 이 창을 닫으셔도 됩니다."
- 토큰 수신 후 즉시 서버 종료.
- 5분 무응답 시 자동 종료 + 데스크탑은 Splash로 복귀.

### 5.3 토큰 저장
- `keyring` 라이브러리, Windows Credential Manager 사용.
- 키: `service="ai-time-tracker"`, `username="default"`.
- 값: JSON 문자열 `{access_token, refresh_token, expires_at}`.

### 5.4 토큰 갱신
- 앱 시작 시 `expires_at`이 현재 시각 + 5분보다 작으면 `supabase.auth.refresh_session()` 호출.
- 성공 → 갱신된 값으로 keyring 덮어쓰기.
- 실패(refresh token 만료/무효) → keyring 삭제 후 Splash 복귀.

### 5.5 웹(my-app)에 추가될 변경

**`app/auth/page.tsx`**:
- 쿼리 `?desktop=1&callback=<URL>` 수신 시 sessionStorage에 보관 (Google OAuth로 가는 동안 유지).

**`app/auth/callback/route.ts`**:
- Supabase code exchange 후, sessionStorage에 desktop 모드 표시가 있으면:
  - `callback` URL이 `^http://localhost:53682/callback$` 정규식과 일치하는지 검증. 불일치 시 400.
  - 일치 시 `${callback}?access_token=...&refresh_token=...&expires_at=...` 으로 302 redirect.
- desktop 모드 아니면 기존대로 `/dashboard`.

**Supabase 대시보드**: 기존 등록된 Redirect URL(`http://localhost:3000/auth/callback`) 외 추가 필요 여부는 구현 시 검증. (웹의 redirect는 next.js 내부 응답이라 Supabase 입장에선 별도 등록 불필요할 가능성 큼.)

### 5.6 프로필 fetch
- 인증 직후 한 번: `supabase.auth.get_user()`로 `email` + `user_metadata` 수신.
- 결과 메모리 캐싱 → 오늘 탭 인사말, 설정 프로필 카드에 사용.
- 로그아웃 시 클리어.

### 5.7 미인증 동작
- 트래커 워커는 **인증 전엔 시작 안 함**.
- Splash X = 앱 종료, 트레이 아이콘 생성 안 함.

## 6. 데이터 흐름

### 6.1 신호 (트래커 → GUI)
- `tick(app_id: int | None, seconds_today_for_app: int)` — 매 초.
- `app_changed(new_app_id: int | None)` — 활성 앱 변경.
- `session_recorded(app_id: int, duration: int)` — 세션 저장 직후.

### 6.2 제어 (GUI → 트래커)
- `pause()` — 진행 중 세션 정상 종료 후 새 세션 안 만듦. 폴링은 계속.
- `resume()` — 정상 작동 복귀.
- `stop()` — 진행 중 세션 종료 후 스레드 종료.

### 6.3 영속 상태
- **SQLite (`tracker.db`)**: 기존대로. 앱·세션 데이터. 본 Phase에서 스키마 변경 없음.
- **`settings.json`** (`%APPDATA%\TimeTracker\settings.json`): 테마 선택, 자동 실행 여부.
- **Credential Manager**: 토큰 (위 §5.3).
- **레지스트리** (`HKCU\...\Run`): 자동 실행 켜졌을 때만.

## 7. 닉네임 처리

- 표시 단계에서 14자 + "…" 트렁케이트하는 함수 하나(`format_nickname(name: str) -> str`).
- 적용 위치: 오늘 탭 인사말, 설정 프로필 카드 닉네임.
- 닉네임을 편집하는 UI는 본 Phase에 없음. 필요해질 때 별도 단계에서 추가.

## 8. 테스트 전략

### 8.1 자동 테스트 (pytest)
신규 추가:
- `test_auth.py` — 토큰 저장/불러오기/갱신 (keyring 모킹), 콜백 서버 토큰 파싱.
- `test_settings_store.py` — `settings.json` 읽기/쓰기.
- `test_autostart.py` — 레지스트리 쓰기/삭제 (테스트용 키 이름 사용).
- `test_format_nickname.py` — 트렁케이트 함수.

유지:
- 기존 `test_db.py`, `test_repositories.py`는 변경 없음.

### 8.2 수동 검증 체크리스트

Phase 1b 종료 시 사용자가 직접 체크한다.

**로그인**
- [ ] 최초 실행 시 Splash 등장
- [ ] "시작하기" → 브라우저 자동 오픈 + 로그인 대기 창 표시
- [ ] 웹 /auth에서 Google 로그인 완료 → 데스크탑이 자동으로 메인 진입
- [ ] 재실행 시 Splash 건너뛰고 바로 메인 진입
- [ ] 콜백 5분 타임아웃 시 Splash 복귀

**트래커**
- [ ] 등록된 앱 활성화 → 오늘 탭 시간 1초마다 ↑
- [ ] 다른 앱으로 전환 시 활성 표시 이동
- [ ] 등록 안 된 앱은 추적 안 됨

**메인 윈도우**
- [ ] X 누르면 트레이로 숨김, 추적 유지
- [ ] 라이트/다크 전환 즉시 모든 위젯 반영
- [ ] 닉네임 15자 초과 시 인사말 한 줄로 유지

**앱 추가**
- [ ] 탭 활성 동안 새 창 띄우면 후보 리스트에 즉시 등장
- [ ] 이미 등록된 앱은 회색·비활성
- [ ] 체크 후 등록 → 오늘 탭으로 이동

**트레이**
- [ ] 좌클릭으로 메인 토글
- [ ] 우클릭 메뉴: 오늘 보기 / 일시정지 / 종료
- [ ] 일시정지 시 아이콘 회색, 라벨 "재개"로 변경
- [ ] 재개 후 정상 추적 복귀
- [ ] "종료" 누르면 추적도 멈춤

**설정**
- [ ] 자동 실행 켠 후 재부팅하면 트레이로 자동 진입
- [ ] 등록된 앱 "제거" 시 즉시 리스트에서 사라짐, 과거 세션 데이터는 보존됨
- [ ] 로그아웃 후 Splash 복귀

**테마**
- [ ] 라이트/다크 두 테마에서 모든 화면이 가독성 OK, 깨진 곳 없음

## 9. 구현 순서

각 단계는 그 자체로 동작 확인 가능한 상태로 끝낸다.

1. 빈 PySide6 윈도우 띄우기 + Titan One 폰트 로드
2. 메인 윈도우 골격 (3탭 + 사이드바 + 푸터, 내용은 빈 상태)
3. 라이트/다크 테마 스타일시트 + 화면 탭에서 즉시 전환
4. 기존 Tracker를 QThread로 래핑 + tick 신호 → "오늘" 탭 실시간 표시
5. "앱 추가" 탭 — 활성 창 감지 누적 + 체크박스 등록
6. 트레이 아이콘 + 우클릭 메뉴 (오늘 보기 / 일시정지 / 종료)
7. 일시정지 상태 처리 (아이콘 회색, 메뉴 라벨 토글)
8. 설정 탭 — 자동 실행 토글 + 등록된 앱 제거 + `settings.json` 영속화
9. Splash 화면 (시작하기 버튼)
10. 로그인 대기 창 (별도 컴포넌트, 동작 가능 상태)
11. 데스크탑 콜백 서버 + 토큰 keyring 저장
12. 웹 my-app `/auth`, `/auth/callback`에 desktop 모드 분기 추가
13. 로그인 흐름 전체 wiring (Splash → 브라우저 → 토큰 → 메인 진입)
14. 프로필 fetch + 오늘 탭 인사말 + 설정 프로필 카드 + 로그아웃
15. 토큰 자동 갱신 + 실패 시 Splash 복귀
16. 전체 수동 체크리스트 통과

## 10. 의존성 및 환경

**Python 패키지 (`desktop/pyproject.toml`)**:
```
PySide6>=6.6
supabase>=2.0
keyring>=24.0
```

**번들 리소스 (`desktop/src/desktop/gui/`)**:
- `fonts/TitanOne-Regular.ttf` (Google Fonts에서 다운로드, 라이선스 SIL OFL)
- `resources/icon_active.png`, `resources/icon_paused.png` (간단 PNG)

**Supabase 설정 (수동, 한 번)**:
- Redirect URL 추가는 구현 시 검증 후 필요하면 등록.

**Windows**:
- 자동 실행: `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` 키 사용 (관리자 권한 불필요).
- 데이터 디렉토리: `%APPDATA%\TimeTracker\` (없으면 첫 실행 시 생성).

## 11. 알려진 한계 (Phase 1b 범위 내 의도된 단순화)

- 로그인 필수 — 인터넷 없으면 첫 사용 불가. 단, 한 번 로그인하면 캐시된 토큰으로 오프라인에서도 추적 가능 (다음 갱신 시점까지).
- 단일 사용자 (Credential Manager 키가 `username=default` 고정).
- 자동 실행은 Windows만 (다른 OS 미지원 — 이미 Phase 1a부터 Windows-only).
- 데이터는 로컬에만 — 다른 PC와 합산 안 됨 (Phase 3에서 해결).
- 멈춰진 일시정지를 잊으면 무한히 정지 상태 (트레이 아이콘 회색이 유일한 시각적 단서).
- 시간제 일시정지(15분 등) 없음.
- 앱 등록 시 .exe 파일 직접 선택 불가 — 반드시 실행 중인 창에서만.
