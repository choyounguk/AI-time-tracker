# AI Time Tracker 개발 계획서

> 본 문서는 Claude Code에 전달하여 개발을 진행하기 위한 상세 명세서입니다.

---

## 0. 프로젝트 정보

- **프로젝트명(임시)**: AI Time Tracker
  - 후보: SmartTimeTracker / FocusLog / ClockMate / TimeMate / TrackIt
- **플랫폼**: Windows 10/11 전용
- **UI 언어**: 한국어 (다국어 확장 고려 가능)
- **목적**: 사용자가 등록한 앱의 사용 시간을 자동으로 추적하고, 사용 패턴을 분석·비교하여 시간 관리를 돕는 데스크톱 애플리케이션
- **차별점**:
  - 화이트리스트 방식의 정확한 추적 (불필요한 데이터 X)
  - 활성 창 + 유휴 감지 + 단축키 일시정지로 정확도 극대화
  - LLM 없이 100% 무료, 로컬 동작 (프라이버시 보호)
  - 옵션 토글로 가벼운 사용도 가능

---

## 1. 핵심 기능

### 1.1 앱 등록 및 관리
- **화이트리스트 방식**: 사용자가 추적하고 싶은 앱만 직접 등록
- **등록 방법**:
  1. 현재 실행 중인 앱 목록에서 선택
  2. 실행 파일(.exe) 경로로 직접 지정
  3. 앱 이름으로 검색
- 앱별 설정:
  - 별칭(닉네임) 지정 가능
  - 아이콘 자동 추출
  - 카테고리 지정
  - 추적 on/off 토글

### 1.2 시간 측정
- **측정 기준**: 활성 창(Active Window) — 실제로 포그라운드에서 사용 중인 앱만 카운트
- **유휴 시간 감지**: 마우스/키보드 입력이 N분(기본 5분, 설정 가능) 동안 없으면 자동 일시정지
- **수동 일시정지 단축키**:
  - 사용자 정의 가능한 글로벌 단축키 (기본값: `Ctrl + Alt + P`)
  - 회의/영상 시청 등 "화면은 켜져 있지만 실제 작업이 아닌" 상황에서 활용
  - 다시 누르면 재개
- **측정 간격**: 1초 단위
- **자정 기준 일별 데이터 자동 분할** (00:00 넘어가면 다음 날 세션으로 새로 기록)

### 1.3 브라우저 도메인별 구분
- 추적 대상이 브라우저(Chrome, Edge, Firefox, Whale 등)일 때 도메인 단위로 별도 기록
  - 예: `Chrome - youtube.com`, `Chrome - notion.so`, `Chrome - github.com`
- **구현 방식 (단계별)**:
  - **MVP**: 창 제목(Window Title) 파싱으로 도메인 추출 (브라우저별 제목 형식 룰 적용)
  - **개선**: Windows UI Automation API (UIA)로 주소창 직접 읽기
  - **(향후 확장)** 별도 브라우저 확장 프로그램 제작 시 최고 정확도

### 1.4 통계 및 비교
- **기간별 보기**: 오늘 / 어제 / 이번 주 / 지난 주 / 이번 달 / 지난 달 / 사용자 지정 범위
- **비교 모드**:
  - 어제 vs 오늘
  - 이번 주 vs 지난 주
  - 같은 요일 비교 (예: 지난 월요일 vs 이번 월요일)
  - 사용자 지정 두 기간 비교
- **시각화**:
  - 시간대별 히트맵 (24시간 × 7일)
  - 앱별 사용 시간 막대 그래프
  - 카테고리별 도넛 차트
  - 일별 사용 시간 추세선
  - 비교 차트 (좌우 분할 또는 오버레이)

### 1.5 카테고리 자동 분류 (룰 기반, LLM 없음)
- **사전 정의 매핑 DB** 내장 (`config/app_categories.json`)
  - 예: `chrome.exe → 브라우저`, `Code.exe → 개발`, `Discord.exe → 소통`, `youtube.com → 엔터테인먼트`
- 등록 안 된 새 앱은 사용자가 직접 카테고리 지정
- 카테고리 추가/수정/삭제 가능
- **기본 카테고리**: 개발 / 업무 / 학습 / 소통 / 엔터테인먼트 / SNS / 기타

### 1.6 사용 패턴 인사이트 (룰 기반)
- 자동 생성되는 인사이트 예시:
  - "어제보다 SNS 사용 시간이 40% 증가했어요"
  - "이번 주 가장 집중한 시간대는 오후 2-4시예요"
  - "지난 주 평일 대비 학습 앱 사용이 1시간 30분 줄었어요"
  - "주말 엔터테인먼트 사용이 평일보다 3배 많아요"
  - "이번 주 목표 달성률: 4개 중 3개 ✅"
- 통계 비교 + 임계값 규칙으로 구현 (단순 if-else 기반)

### 1.7 주간/월간 리포트 (템플릿 기반)
- 매주 일요일 23:59 / 매월 마지막 날 자동 생성
- **리포트 내용**:
  - 총 사용 시간 / 카테고리별 비중
  - 가장 많이 쓴 앱 Top 5 (변동 화살표 포함)
  - 지난 기간 대비 변화율
  - 일별 평균 사용 시간
  - 가장 활동적인 시간대
  - 목표 달성 현황
  - 인사이트 3-5개 자동 추가
- **내보내기**: HTML / PDF

---

## 2. 부가 기능

### 2.1 앱별 사용 시간 목표/한도
- 각 등록 앱마다 일별 설정:
  - **목표 시간(min)**: 최소 이만큼은 쓰고 싶을 때 (예: VS Code 일 4시간)
  - **한도 시간(max)**: 이만큼 이상은 쓰지 않고 싶을 때 (예: YouTube 일 1시간)
- 카테고리 단위로도 설정 가능 (예: 엔터테인먼트 카테고리 전체 일 2시간 한도)
- 대시보드에 진행률 시각화 (프로그레스 바, 색상 변화)

### 2.2 한도 초과 알림
- **Windows 시스템 알림(Toast)** 사용
- **알림 시점** (사용자 설정 가능):
  - 한도의 80% 도달
  - 한도 100% 도달
  - 초과 후 매 30분 (선택)
- **알림 유형**:
  - 부드러운 알림: 시스템 알림 영역 표시
  - 적극적 알림: 화면 중앙 팝업 (포커스 가로채지 않음)
- 앱별로 알림 on/off 가능
- "오늘은 그냥 무시" 옵션 (당일 추가 알림 X)

### 2.3 자동 시작 + 트레이 아이콘 (설정에서 토글 가능)
- **자동 시작** (옵션):
  - on 시: Windows 부팅 후 자동 실행 (레지스트리 등록)
  - off 시: 사용자가 직접 실행
- **트레이 아이콘** (옵션):
  - on 시: 작업표시줄 우측 트레이 영역에 상주
    - **좌클릭**: 메인 창 열기/숨기기
    - **우클릭 메뉴**:
      - 현재 추적 중: [앱 이름]
      - 일시정지 / 재개
      - 통계 보기
      - 설정
      - 종료
  - 메인 창 X 클릭 시 종료가 아닌 트레이로 최소화 (트레이 on일 때)
  - off 시: 작업표시줄에만 표시, X 누르면 완전 종료

### 2.4 포모도로 타이머 (설정에서 토글 가능)
- on 시 활성화, off 시 메뉴/기능 비표시
- **동작 방식**:
  - 등록 앱 사용 시작 시 자동으로 25분 카운트다운 시작 (시간 조정 가능)
  - 25분 후 "휴식하세요" 알림 + 5분 휴식 카운트다운
  - 4사이클 후 긴 휴식(15-30분) 권장 알림
- **세부 옵션**:
  - 집중 시간 (기본 25분, 조정 가능)
  - 짧은 휴식 (기본 5분)
  - 긴 휴식 (기본 20분)
  - 자동 시작 여부 (휴식 후 다음 사이클 자동 시작)
  - 특정 앱에서만 포모도로 적용 (예: VS Code, Photoshop에서만)
- 포모도로 사이클 별도 통계 (완료한 사이클 수, 평균 일일 사이클 등)

### 2.5 데이터 내보내기
- **CSV**: 원본 세션 로그 (앱, 도메인, 시작, 종료, 사용시간(초), 카테고리)
- **PDF**: 주간/월간 리포트 (시각화 포함)
- 기간 지정 가능
- 인코딩: UTF-8 with BOM (Excel 한글 깨짐 방지)

---

## 3. 기술 스택

### 3.1 언어 및 프레임워크
- **언어**: Python 3.11+
- **UI 프레임워크**: PySide6 (Qt 6 공식 바인딩, LGPL, 상용/개인 모두 무료)
- **선택 이유**:
  - Windows API 접근이 쉬움 (pywin32)
  - 데이터 처리 라이브러리 풍부
  - 학생 개발자에게 친숙한 언어
  - PyInstaller로 단일 .exe 배포 가능

### 3.2 주요 라이브러리
| 용도 | 라이브러리 |
|---|---|
| Windows API (활성 창, 프로세스 정보) | `pywin32` |
| 프로세스 모니터링 | `psutil` |
| 키보드/마우스 감지, 글로벌 단축키 | `pynput` |
| 로컬 DB | `sqlite3` (Python 내장) |
| ORM (선택) | `SQLAlchemy` |
| GUI | `PySide6` |
| 차트 | `pyqtgraph` (실시간 친화) 또는 `matplotlib` |
| PDF 생성 | `reportlab` |
| 자동 시작 설정 | `winreg` (Python 내장) |
| 로깅 | `logging` (Python 내장) |
| 빌드 | `PyInstaller` |

### 3.3 개발 환경
- IDE: VS Code (Python 확장)
- 가상 환경: `venv` 또는 `uv`
- 패키지 관리: `pip` + `requirements.txt` (또는 `pyproject.toml`)

---

## 4. 아키텍처

### 4.1 모듈 구조 (디렉토리 트리)
```
ai-time-tracker/
├── main.py                         # 진입점
├── requirements.txt
├── README.md
│
├── core/                           # 핵심 추적 로직
│   ├── __init__.py
│   ├── tracker.py                  # 활성 창 추적 (백그라운드 스레드)
│   ├── idle_detector.py            # 유휴 시간 감지
│   ├── browser_parser.py           # 브라우저 도메인 추출
│   └── hotkey_manager.py           # 글로벌 단축키
│
├── data/                           # 데이터 계층
│   ├── __init__.py
│   ├── database.py                 # SQLite 연결/세션
│   ├── models.py                   # 데이터 모델 (App, Session, Category, Goal 등)
│   ├── repositories.py             # DB 쿼리 모음
│   └── migrations/                 # 스키마 마이그레이션
│
├── analysis/                       # 분석/리포트
│   ├── __init__.py
│   ├── stats.py                    # 기간별 통계 집계
│   ├── insights.py                 # 룰 기반 인사이트 생성
│   ├── categorizer.py              # 카테고리 자동 분류
│   └── report.py                   # 주간/월간 리포트
│
├── features/                       # 부가 기능
│   ├── __init__.py
│   ├── pomodoro.py                 # 포모도로 타이머
│   ├── goals.py                    # 목표/한도 관리
│   └── notifier.py                 # 알림 시스템 (Windows Toast)
│
├── ui/                             # GUI
│   ├── __init__.py
│   ├── main_window.py              # 메인 창
│   ├── views/
│   │   ├── dashboard_view.py
│   │   ├── apps_view.py
│   │   ├── stats_view.py
│   │   ├── pomodoro_view.py
│   │   └── settings_view.py
│   ├── widgets/                    # 재사용 위젯
│   │   ├── chart_widget.py
│   │   ├── stat_card.py
│   │   └── app_list_item.py
│   ├── tray.py                     # 트레이 아이콘
│   └── resources/                  # 아이콘, 스타일시트
│
├── utils/                          # 유틸리티
│   ├── __init__.py
│   ├── autostart.py                # Windows 자동 시작
│   ├── exporter.py                 # CSV/PDF 내보내기
│   ├── config.py                   # 설정 로드/저장
│   └── logger.py
│
├── config/
│   ├── app_categories.json         # 사전 정의 카테고리 매핑
│   └── default_settings.json
│
└── tests/
    └── ...
```

### 4.2 동작 흐름

```
[앱 시작]
    │
    ├─→ 설정 로드 (자동시작/트레이/포모도로 등 토글 상태 확인)
    ├─→ DB 초기화 (없으면 생성, 있으면 마이그레이션)
    ├─→ 카테고리 매핑 로드
    │
    ├─→ 트레이 아이콘 표시 (옵션 on이면)
    ├─→ 백그라운드 트래커 스레드 시작
    │       │
    │       ├─ [1초마다 루프]
    │       │     ├─ 활성 창 정보 가져오기 (pywin32)
    │       │     ├─ 등록된 앱인지 확인
    │       │     ├─ 브라우저면 도메인 추출
    │       │     ├─ 유휴 상태 확인 (pynput 마지막 입력 시각)
    │       │     ├─ 일시정지 상태 확인 (단축키 토글)
    │       │     │
    │       │     ├─ 이전 세션과 동일 → 시간 누적
    │       │     ├─ 다른 앱/도메인 → 이전 세션 종료, 새 세션 시작
    │       │     └─ 한도 임계값 도달 시 알림 트리거
    │       │
    │       └─ 자정 도달 시 진행 중 세션 분할
    │
    ├─→ 글로벌 단축키 리스너 시작 (pynput)
    ├─→ 포모도로 매니저 시작 (옵션 on이면)
    └─→ 메인 윈도우 표시 (옵션에 따라 숨김 가능)

[사용자 액션]
    ├─ 통계 조회 → DB 집계 쿼리 → 차트 렌더링
    ├─ 앱 등록 → DB insert → 트래커가 즉시 반영
    ├─ 설정 변경 → 즉시 반영 (트래커 재시작 X)
    └─ 종료 → 진행 중 세션 종료, 데이터 flush, 클린업
```

### 4.3 스레드 모델
- **메인 스레드**: UI (Qt 이벤트 루프)
- **트래커 스레드**: 1초 폴링 (활성 창 + 유휴 감지)
- **단축키 스레드**: pynput 리스너
- **포모도로 스레드**: 타이머 (옵션)
- **DB 접근**: 트래커 스레드는 큐를 통해 메인 DB writer로 전달 (race condition 방지)

---

## 5. 데이터 모델 (SQLite 스키마)

```sql
-- 카테고리
CREATE TABLE categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    color TEXT,                          -- HEX 컬러
    is_default INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);

-- 등록된 앱
CREATE TABLE apps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,                  -- 표시명
    process_name TEXT NOT NULL,          -- 예: chrome.exe
    exe_path TEXT,                       -- 전체 경로 (있으면)
    nickname TEXT,                       -- 사용자 지정 별칭
    category_id INTEGER,
    icon_path TEXT,                      -- 추출된 아이콘 경로
    is_browser INTEGER DEFAULT 0,
    is_active INTEGER DEFAULT 1,         -- 추적 on/off
    created_at TEXT NOT NULL,
    FOREIGN KEY(category_id) REFERENCES categories(id)
);

-- 사용 세션
CREATE TABLE sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app_id INTEGER NOT NULL,
    domain TEXT,                         -- 브라우저인 경우 도메인 (NULL 가능)
    started_at TEXT NOT NULL,            -- ISO 8601
    ended_at TEXT,
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    date TEXT NOT NULL,                  -- YYYY-MM-DD (인덱스용)
    FOREIGN KEY(app_id) REFERENCES apps(id)
);
CREATE INDEX idx_sessions_date ON sessions(date);
CREATE INDEX idx_sessions_app ON sessions(app_id);

-- 목표/한도
CREATE TABLE goals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_type TEXT NOT NULL,           -- 'app' or 'category'
    target_id INTEGER NOT NULL,
    goal_type TEXT NOT NULL,             -- 'min' (목표) or 'max' (한도)
    seconds_per_day INTEGER NOT NULL,
    is_active INTEGER DEFAULT 1,
    notify_at_80 INTEGER DEFAULT 1,
    notify_at_100 INTEGER DEFAULT 1,
    notify_after_every INTEGER DEFAULT 0  -- 초과 후 매 N분 (0이면 안 함)
);

-- 포모도로 사이클
CREATE TABLE pomodoro_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app_id INTEGER,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    cycle_type TEXT NOT NULL,            -- 'focus' / 'short_break' / 'long_break'
    completed INTEGER DEFAULT 0,
    FOREIGN KEY(app_id) REFERENCES apps(id)
);

-- 설정 (key-value)
CREATE TABLE settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- 일일 인사이트 캐시 (재계산 비용 절감)
CREATE TABLE insights_cache (
    date TEXT PRIMARY KEY,
    content_json TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
```

### 기본 설정 키 예시
- `tracking_interval_seconds` = `1`
- `idle_threshold_minutes` = `5`
- `pause_hotkey` = `<ctrl>+<alt>+p`
- `autostart_enabled` = `false`
- `tray_enabled` = `true`
- `pomodoro_enabled` = `false`
- `pomodoro_focus_minutes` = `25`
- `pomodoro_short_break_minutes` = `5`
- `pomodoro_long_break_minutes` = `20`
- `theme` = `light` (기본값) / `dark` / `auto` (시스템 자동)
- `accent_color` = `#111111` (다크 그레이 - 흑백 모던 톤)

---

## 6. UI 구성

### 6.1 메인 창 레이아웃
- 좌측 사이드바 + 우측 메인 콘텐츠 영역
- 사이드바 메뉴:
  1. 🏠 대시보드
  2. 📱 앱 관리
  3. 📊 통계
  4. 🍅 포모도로 (옵션 on일 때만)
  5. ⚙️ 설정

### 6.2 각 화면 상세

**1) 대시보드 (홈)**
- 상단: 오늘 총 사용 시간 (대형 숫자), 추적 중 표시
- 중단 좌: 오늘의 Top 앱 5개 (막대 그래프)
- 중단 우: 카테고리별 분포 (도넛 차트)
- 하단: 자동 생성된 인사이트 카드 2-3개
- 우측 상단: "지금 추적 중: [앱 이름]" 배지

**2) 앱 관리**
- 좌측: 등록된 앱 리스트 (검색/카테고리 필터)
- 우측: 선택한 앱 상세 (별칭, 카테고리, 목표, 한도, 통계 미리보기)
- 하단 버튼: "+ 앱 추가" → 모달 (실행 중인 앱에서 / 파일에서)

**3) 통계**
- 상단: 기간 선택 탭 (오늘/어제/주/월/지정) + 비교 모드 토글
- 메인: 선택한 기간의 차트 (막대/파이/히트맵 전환 가능)
- 하단: 앱별 상세 테이블 (정렬/필터)
- 드릴다운: 앱 클릭 시 해당 앱의 시간대별 패턴

**4) 포모도로 (옵션)**
- 중앙: 큰 원형 타이머 (남은 시간)
- 컨트롤: 시작 / 일시정지 / 리셋 / 스킵
- 우측: 오늘의 사이클 진행 표시 (●●●○ 4개 중 3개 완료)
- 하단: 누적 통계 (이번 주 완료 사이클 수 등)

**5) 설정**
- 일반: 자동 시작, 트레이, 테마, 포인트 컬러
- 추적: 측정 간격, 유휴 임계값, 일시정지 단축키
- 포모도로: on/off 토글, 시간 설정
- 알림: 알림 유형, 시점 설정
- 데이터: 백업/복원, 내보내기, 삭제
- 정보: 버전, 라이선스, 깃허브

### 6.3 디자인 가이드
- **컨셉**: **흑백 모던 미니멀** (Monochrome Modern)
  - 색감 자체에 의존하지 않고 타이포, 여백, 라인으로 정보 위계 표현
  - 참고 분위기: Linear, Notion, Things 3, Vercel Dashboard
- **테마**:
  - **기본값: 라이트**
  - 다크 / 시스템 자동 선택 가능
- **컬러 팔레트**:
  - **라이트 모드**:
    - 배경: `#FFFFFF`
    - 보조 배경/카드: `#F7F7F8`
    - 1차 텍스트: `#111111`
    - 2차 텍스트: `#6B6B6B`
    - 보더/디바이더: `#E5E5E7`
    - 강조(버튼/액티브): `#111111` (텍스트 화이트)
  - **다크 모드**:
    - 배경: `#0A0A0A`
    - 보조 배경/카드: `#161616`
    - 1차 텍스트: `#F5F5F5`
    - 2차 텍스트: `#A0A0A0`
    - 보더/디바이더: `#2A2A2A`
    - 강조(버튼/액티브): `#F5F5F5` (텍스트 블랙)
- **차트 팔레트** (흑백 톤 그라데이션):
  - 카테고리 구분이 필요한 차트는 그레이스케일 7단계 + 패턴/투명도로 구분
  - `#111111 / #3A3A3A / #5C5C5C / #7E7E7E / #A0A0A0 / #C2C2C2 / #E5E5E5`
  - 또는 한 가지 색조의 농도 차이만으로 표현
- **상태 표시 컬러** (꼭 필요한 곳에만, 채도 낮게):
  - 한도 초과 경고: `#C53030` (다크 레드, 채도 낮음)
  - 한도 80% 임박: `#B7791F` (다크 앰버)
  - 정상/성공: 별도 컬러 없이 텍스트 ✓ 마크로 표현
- **한글 폰트**:
  - 우선순위: Pretendard → 시스템 산세리프 → 맑은 고딕
  - 영문/숫자: Pretendard 또는 Inter
- **타이포그래피 위계**:
  - 대형 숫자(오늘 사용 시간 등): 700 weight, 큰 사이즈
  - 헤더: 600 weight
  - 본문: 400-500 weight
  - 보조 정보: 400 weight + 2차 텍스트 컬러
- **모서리**: 8-12px 라운드 (카드/버튼/모달)
- **그림자**: 거의 사용 안 함. 필요 시 매우 얕고 흐릿하게 (라이트 모드에서만)
- **여백**: 충분히 여유롭게. 빈 공간을 두려워하지 않기
- **아이콘**: 라인 스타일 통일 (Lucide / Phosphor 스타일), 채워진 아이콘 지양

---

## 7. 개발 단계 (로드맵)

### Phase 1 — MVP (필수 기능, 약 1-2주)
- [ ] 프로젝트 초기 세팅 (가상환경, 패키지, 기본 구조)
- [ ] SQLite DB 생성/마이그레이션 시스템
- [ ] 활성 창 추적 (pywin32 + psutil)
- [ ] 세션 저장 로직
- [ ] 앱 등록 (실행 중인 앱에서 선택)
- [ ] 기본 메인 창 + 대시보드 (오늘 사용 시간만)
- [ ] 트레이 아이콘 기본 구현

### Phase 2 — 통계 화면 (약 1주)
- [ ] 기간별 통계 화면
- [ ] 비교 모드 (어제/지난 주)
- [ ] 차트 시각화 (막대/파이)
- [ ] 시간대별 히트맵

### Phase 3 — 정확도 강화 (약 1-2주)
- [ ] 유휴 시간 감지 (pynput)
- [ ] 글로벌 단축키 일시정지
- [ ] 카테고리 시스템 + 사전 매핑 자동 분류
- [ ] 브라우저 도메인 파싱 (창 제목 기반)
- [ ] 자동 시작 옵션 (winreg)

### Phase 4 — 고급 기능 (약 1-2주)
- [ ] 목표/한도 설정 UI + 로직
- [ ] Windows Toast 알림
- [ ] 포모도로 타이머 (옵션 토글 포함)
- [ ] 인사이트 자동 생성 (룰 기반)

### Phase 5 — 리포트 & 마무리 (약 1주)
- [ ] 주간/월간 리포트 자동 생성
- [ ] CSV 내보내기
- [ ] PDF 내보내기 (reportlab)
- [ ] 데이터 백업/복원
- [ ] 다크/라이트 테마 완성
- [ ] PyInstaller 빌드 (.exe 생성)

### Phase 6 — 폴리싱 (선택)
- [ ] UI 디테일 다듬기
- [ ] 에러 핸들링/로깅 강화
- [ ] 사용자 매뉴얼/도움말 화면
- [ ] 인스톨러 (Inno Setup)

---

## 8. 기술적 고려사항 및 한계

### 8.1 브라우저 도메인 추적의 한계
- 창 제목 파싱은 브라우저마다 형식이 다르며, 변경될 수 있음
  - Chrome: `페이지 제목 - Google Chrome`
  - Edge: `페이지 제목 — Microsoft​ Edge`
  - Firefox: `페이지 제목 — Mozilla Firefox`
- **시크릿/인코그니토 모드**는 제목이 다르거나 페이지명이 숨겨질 수 있음
- → MVP에서는 창 제목 파싱 + 사용자 정의 룰 (정규식)로 시작. 추후 UI Automation API로 개선

### 8.2 백신 오탐 가능성
- `pynput` (글로벌 키 후킹)이 일부 백신에 의해 의심받을 수 있음
- 코드 서명 인증서 발급으로 완화 가능 (유료, 후순위 과제)
- 사용자 안내: "이 앱은 입력 감지를 사용하지만, 데이터는 100% 로컬에만 저장됩니다"

### 8.3 성능
- 1초 폴링이지만 DB 쓰기는 세션 변경 시에만 발생 → CPU/디스크 부하 미미
- 목표 메모리 사용량: 100MB 이하
- DB 사이즈: 1년 사용 시 약 30-50MB 예상

### 8.4 데이터 보관
- 기본적으로 영구 보관
- 사용자가 원하면 "N개월 이전 데이터 자동 삭제" 옵션 제공
- 백업은 SQLite 파일 복사 방식

### 8.5 멀티 모니터 대응
- 활성 창은 모니터 위치와 무관하게 OS가 제공 → 자동 지원

### 8.6 사용자 계정 분리
- 단일 사용자 가정 (멀티 유저는 스코프 외)
- Windows 사용자별로 데이터가 분리됨 (`%APPDATA%\AITimeTracker\`)

### 8.7 데이터 저장 위치
- DB 파일: `%APPDATA%\AITimeTracker\tracker.db`
- 설정 파일: `%APPDATA%\AITimeTracker\config.json`
- 로그 파일: `%APPDATA%\AITimeTracker\logs\`

---

## 9. 향후 확장 가능 기능 (현재 스코프 외)

- 클라우드 동기화 (여러 PC 사이 통계 공유)
- 모바일 앱 (스마트폰 사용 시간 통합)
- LLM 기반 자연어 질문 (BYOK 방식 — 사용자가 본인 API 키 입력)
- 팀/가족 단위 공유 통계
- 집중 모드 (특정 앱 일시 차단)
- 구글 캘린더 연동
- 음성 알림
- Excel 직접 연동 (xlsx 출력)

---

## 10. 개발 시 추가 결정이 필요한 사항

Claude Code 작업 전 또는 작업 중에 결정할 수 있는 사항들:

1. **프로젝트 최종 이름** (현재: AI Time Tracker 임시) — 나중에 결정
2. **아이콘/로고 디자인** (간단한 ICO 파일이면 충분, AI 도구로 생성 가능)
3. **라이선스** (개인 사용 / MIT / GPL 등 — 깃허브 공개 시) — 나중에 결정
4. **버전 관리** (Git 사용, 깃허브 공개/비공개) — 나중에 결정

### ✅ 이미 결정된 사항
- **기본 테마**: 라이트 (다크 / 시스템 자동 선택 가능)
- **디자인 컨셉**: 흑백 모던 미니멀 (Monochrome Modern)
- **포인트 컬러**: 블랙 `#111111` (라이트) / 화이트 `#F5F5F5` (다크)

---

## 11. Claude Code 작업 시 권장 진행 순서

1. **Phase 1 MVP를 한 번에** 만들지 말고, 다음 순서로 단계별 요청:
   - "프로젝트 구조와 가상환경부터 세팅해줘"
   - "DB 스키마와 모델부터 만들어줘"
   - "활성 창 추적 로직 (core/tracker.py)부터 만들어줘. 일단 콘솔에 로그만 찍어보자"
   - "메인 윈도우와 대시보드 화면 만들어줘"
   - …
2. 각 모듈 완성 후 **수동 테스트**로 동작 확인 후 다음 단계
3. 막히는 부분은 별도 대화로 디버깅 요청

---

**문서 작성일**: 2026-05-21
**작성**: 바울 + Claude
**버전**: v1.1 (디자인 컨셉 확정 — 흑백 모던)
