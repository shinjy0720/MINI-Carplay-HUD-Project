package com.evo6.minihud.core;

/**
 * 접속 승인 서버 설정. 빌드 때 GitHub Actions 가 저장소 변수(Settings → Secrets and variables → Actions → Variables)
 * AUTH_URL / AUTH_PUBKEY 로 이 파일을 덮어쓴다. 둘 다 비어 있으면 승인 없이 열린다(서버를 만들기 전).
 *
 *  - URL    : Cloudflare Worker 주소(예: https://mini-access.xxx.workers.dev), 끝에 / 없이
 *  - PUBKEY : 서버의 /pubkey 가 보여 주는 서명 확인용 공개키(SPKI, base64) — 서버만 승인 증서를 만들 수 있다
 */
public final class AccessConfig {
    public static final String URL = "";
    public static final String PUBKEY = "";

    private AccessConfig() {}
}
