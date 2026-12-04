package com.evo6.minihud.core;

/**
 * 접속 승인 서버 설정(공개 값 — 비밀 아님). 저장소 변수(Settings → Secrets and variables → Actions → Variables)
 * AUTH_URL / AUTH_PUBKEY 로 이 파일을 덮어쓴다. 둘 다 비어 있으면 승인 없이 열린다(서버를 만들기 전).
 *
 *  - URL    : Cloudflare Worker 주소(예: https://mini-access.xxx.workers.dev), 끝에 / 없이
 *  - PUBKEY : 서버의 /pubkey 가 보여 주는 서명 확인용 공개키(SPKI, base64) — 서버만 승인 증서를 만들 수 있다
 */
public final class AccessConfig {
    public static final String URL = "https://mini-access.shinjy0720.workers.dev";
    public static final String PUBKEY = "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAE1mhxCVWE4PK79sd4/Srt7zE0BrDH3gioqWWR1elooeGTgwKwHKLMGy0tmomR6bBiCBKlCVnQXoKlD4qPUIP2aw==";

    private AccessConfig() {}
}
