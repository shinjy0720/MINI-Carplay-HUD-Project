# 텔레그램 접속 승인 서버

앱(Android·PC)을 켜면 닉네임으로 승인을 요청하고, 관리자 텔레그램으로 온 메시지에서
**[1시간] [2시간] [12시간] [24시간] [무제한] [거절]** 중 하나를 누르면 그 기기만 열립니다.

- 승인 증서는 서버가 서명하고 앱이 내장 공개키로 확인합니다. 그래서 **승인받은 뒤에는 인터넷이 없어도**(무선 OBD 연결 중) 기간 동안 열립니다. 무선 OBD 에 연결하기 **전에** 앱을 켜서 승인을 받으세요.
- 증서는 요청한 기기에서만 맞습니다. 기기 시계를 뒤로 돌리면 잠깁니다.
- 1시간·2시간은 **관리자가 승인한 순간부터** 셉니다. 시간이 끝나면 진행 중인 작업은 마치고, 새 작업은 막고 다시 승인 화면이 나옵니다.
- 텔레그램에서 `/list` → 승인 목록과 [취소] 버튼. 취소하면 그 앱이 다음에 인터넷에 연결될 때 잠깁니다(인터넷이 없는 동안은 남은 기간까지 열림).
- 앱 업데이트(지금 업데이트)는 승인 없이도 됩니다.
- 저장소 변수 `AUTH_URL` / `AUTH_PUBKEY` 가 없으면 앱은 잠금 없이 빌드됩니다(서버를 만들기 전 상태).

## 만들기 (무료, 약 15분)

### 1. 텔레그램 봇
1. 텔레그램에서 **@BotFather** → `/newbot` → 봇 이름, 아이디(…bot 으로 끝남) 입력.
2. 받은 **토큰**(`123456:ABC…`)을 적어 둡니다.

### 2. Cloudflare Worker
1. https://dash.cloudflare.com 가입(무료) → **Workers & Pages** → **Create** → **Create Worker** → 이름 `mini-access` → **Deploy**.
2. **Edit code** → 기존 내용을 지우고 이 폴더의 `worker.js` 전체를 붙여넣기 → **Deploy**.
3. 왼쪽 **Storage & Databases → KV** → **Create** → 이름 `mini-access`.
4. Worker `mini-access` → **Settings → Bindings → Add → KV namespace** → Variable name **`ACCESS`**, namespace `mini-access` → 저장.
5. **Settings → Variables and Secrets → Add** (Type: **Secret**) 두 개:
   - `BOT_TOKEN` = 1단계의 봇 토큰
   - `ADMIN_CODE` = 직접 정한 긴 비밀 문구(예: 영문·숫자 20자 이상). 남에게 알려 주지 마세요.
   → **Deploy**.

### 3. 설정 마무리
1. 브라우저로 `https://mini-access.<내 서브도메인>.workers.dev/setup?code=<ADMIN_CODE>` 를 엽니다.
   → "웹훅: 등록됨" 과 함께 **AUTH_URL**, **AUTH_PUBKEY** 두 줄이 나옵니다.
2. 텔레그램에서 내 봇에게 `/admin <ADMIN_CODE>` 를 보냅니다 → "관리자로 등록됐습니다".
3. GitHub 저장소 → **Settings → Secrets and variables → Actions → Variables** 탭 → **New repository variable** 로
   `AUTH_URL`, `AUTH_PUBKEY` 를 위 값 그대로 넣습니다.
4. **Actions** 에서 `Build Installer APK`, `Build Installer EXE` 를 **Run workflow** 로 한 번씩 실행
   (또는 다음 앱 수정 때 자동). 이 빌드부터 잠금이 켜지고, 기존 앱은 자동 업데이트로 받습니다.

## 바꾸고 싶을 때
- 승인 시간 종류: `worker.js` 맨 위 `TYPES`.
- 관리자 바꾸기: 새 텔레그램 계정에서 `/admin <ADMIN_CODE>`.
- 서명 키를 새로 만들면(KV 의 `key:priv`, `key:pub` 삭제 후 `/setup`) `AUTH_PUBKEY` 도 바꿔서 앱을 다시 빌드해야 하고, 기존 승인은 모두 무효가 됩니다.
