# EV 충전소 스마트그리드 관리 시스템 — Spring Boot 백엔드

## 프로젝트 개요

다중 EV 충전소를 대상으로 실시간 텔레메트리 수집, AI 기반 충전 스케줄 최적화, LLM 챗봇 연동을 제공하는 스마트그리드 관리 백엔드 시스템입니다.

MQTT 브로커를 통해 IoT 기기에서 실시간 전력 데이터를 수신하고, AI 서버에 스케줄 최적화를 요청한 뒤 결과를 저장·제공합니다. 운영자는 REST API와 SSE 스트림을 통해 충전소 현황을 실시간으로 모니터링할 수 있습니다.

---

## 기술 스택

| 분류 | 기술 |
|------|------|
| **언어 / 런타임** | Java 21 |
| **프레임워크** | Spring Boot 4.0.3 |
| **ORM** | Spring Data JPA / Hibernate |
| **데이터베이스** | PostgreSQL |
| **메시징** | Eclipse Paho MQTT, Spring Integration MQTT |
| **API 문서** | SpringDoc OpenAPI (Swagger UI) |
| **빌드** | Gradle |
| **컨테이너** | Docker |

---

## 시스템 아키텍처

```
[IoT 충전기 / 시뮬레이터]
        │  MQTT (smartgrid/telemetry)
        ▼
[MQTT Broker]
        │
        ▼
[Spring Boot 백엔드]
 ├─ MqttSubscriber        ← 텔레메트리 수신
 ├─ DataProcessingService ← 데이터 파싱 + SSE 브로드캐스트
 ├─ TelemetryPersistenceService ← PostgreSQL 저장
 │
 ├─ AiRequestBuilderService ← 요청 데이터 빌드
 ├─ AiService              ← AI 서버 HTTP 통신 (스케줄 최적화)
 ├─ SchedulingService      ← 스케줄 결과 저장 + 변환
 │
 ├─ ChatService            ← LLM 챗봇 연동
 ├─ WeatherApiService      ← 기상청 공공 API 연동
 │
 └─ REST API (Controller 계층)
        │
        ▼
[프론트엔드 / 대시보드]
```

---

## 주요 기능

### 1. 실시간 텔레메트리 수집 (MQTT + SSE)
- MQTT 토픽(`smartgrid/telemetry`)에서 충전소별 전력 계측, 충전기 상태, SoC 데이터 수신
- `DataProcessingService`에서 파싱 후 SSE(Server-Sent Events)로 클라이언트에 실시간 브로드캐스트
- `TelemetryPersistenceService`에서 PostgreSQL에 Upsert 처리 및 시간별 스냅샷 저장

### 2. AI 충전 스케줄 최적화
- 기상 데이터, 과거 수요 데이터, 제약 조건을 조합해 AI 서버에 최적화 요청
- 스케줄 결과(충전소별 시간대별 충전량 계획)를 DB에 저장
- 오늘/내일/날짜별/히스토리 조회 API 제공

### 3. LLM 챗봇 연동
- 사용자 질의에서 Intent를 분류하고 DB 컨텍스트를 구성해 LLM 서버에 전달
- 충전소 상태, 스케줄 요약, 수요 예측 등 도메인 특화 답변 지원

### 4. 기상청 공공 API 연동
- 단기예보 API와 ASOS(종관기상) API를 통해 기상 데이터 수집
- AI 스케줄 요청 시 기상 데이터를 입력 피처로 포함

### 5. IoT 제어 명령
- MQTT 발행을 통해 충전기 응급 정지 / 재시작 명령 전송
- REST API(`POST /api/control/command`)로 트리거

---

## 패키지 구조

```
src/main/java/com/capstone/capstone/
├── config/          # MqttConfig, RestConfig
├── controller/      # REST API 엔드포인트 (7개)
├── dto/             # 요청/응답 DTO (MQTT 페이로드 포함)
│   └── mqtt/        # MQTT 메시지 모델
├── entity/          # JPA 엔티티 (14개)
├── mqtt/            # MQTT 구독자 / 발행자
├── repository/      # Spring Data JPA 레포지토리 (16개)
└── service/         # 비즈니스 로직 (11개 서비스)
```

---

## 데이터베이스 스키마 (PostgreSQL, 12개 테이블)

```
charging_station ─┬─ charger
                  ├─ station_state ── power_metrics
                  │                └─ charger_state
                  ├─ constraints
                  └─ hourly_snapshot

schedule_job ──── schedule_result ── hourly_plan
                                  ├─ cluster_forecast
                                  └─ station_demand_forecast
```

전체 스키마: [`src/main/resources/reset_schema.sql`](src/main/resources/reset_schema.sql)

---

## REST API 목록

| 메서드 | 경로 | 설명 |
|--------|------|------|
| GET | `/api/telemetry/latest` | 최신 텔레메트리 데이터 조회 |
| GET | `/api/telemetry/db-status` | DB 충전소 상태 조회 |
| GET | `/api/telemetry/stream` | SSE 실시간 스트림 |
| GET | `/api/schedule/today` | 오늘 스케줄 조회 |
| GET | `/api/schedule/tomorrow` | 내일 스케줄 조회 |
| GET | `/api/schedule/history` | 스케줄 히스토리 |
| GET | `/api/schedule/llm-summary` | LLM 스케줄 요약 텍스트 |
| POST | `/api/chat/message` | 챗봇 메시지 전송 |
| GET | `/api/stats/daily` | 일일 집계 통계 |
| GET | `/api/stats/solar/today` | 오늘 태양광 발전 현황 |
| POST | `/api/control/command` | IoT 제어 명령 (정지/재시작) |
| POST | `/ai/v2/send` | AI 서버 스케줄 요청 전송 |
| POST | `/ai/result` | AI 서버 결과 수신 콜백 |

> Swagger UI: 서버 실행 후 `http://localhost:8080/swagger-ui.html`

---

## 로컬 실행 방법

### 사전 요구사항
- Java 21
- PostgreSQL 실행 중
- MQTT 브로커 실행 중 (예: Mosquitto)

### 설정

`src/main/resources/application.properties`의 환경변수를 실제 값으로 교체:

```properties
spring.datasource.url=jdbc:postgresql://{DB_HOST}:5432/{DB_NAME}
spring.datasource.username={DB_USERNAME}
spring.datasource.password={DB_PASSWORD}
mqtt.broker-url=tcp://{MQTT_HOST}:1883
ai.server.host={AI_SERVER_HOST}
weather.asos.key={WEATHER_ASOS_KEY}
weather.forecast.key={WEATHER_FORECAST_KEY}
```

DB 스키마 초기화:
```sql
-- reset_schema.sql 실행
psql -U {username} -d {dbname} -f src/main/resources/reset_schema.sql
```

### 빌드 및 실행

```bash
./gradlew bootRun
```

### Docker

```bash
./gradlew bootJar
docker build -t capstone-spring .
docker run -p 8080:8080 capstone-spring
```
