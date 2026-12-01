package com.evo6.minihud.core;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * OTA: GitHub 최신 릴리스에서 설치 payload(zip)를 받아 SHA-256 검증 후 압축을 푼다.
 * 순수 Java(안드로이드·PC 공용). 토큰 불필요(공개 저장소의 릴리스 자산).
 *
 * 흐름: fetchLatest() → download() → unzipTo().
 */
public final class Ota {

    public static final String OWNER = "shinjy0720";
    public static final String REPO = "MINI-Carplay-HUD-Project";

    /** 릴리스 요약: 태그 + payload zip URL + SHA256SUMS URL. */
    public static final class Release {
        public final String tag, payloadUrl, sumsUrl;
        Release(String tag, String payloadUrl, String sumsUrl) { this.tag = tag; this.payloadUrl = payloadUrl; this.sumsUrl = sumsUrl; }
    }

    public interface Log { void line(String s); }

    private static final int TIMEOUT = 20000;

    // ---------------------------------------------------------------- HTTP

    private static HttpURLConnection open(String url) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(TIMEOUT);
        c.setReadTimeout(TIMEOUT);
        c.setInstanceFollowRedirects(true);
        c.setRequestProperty("User-Agent", "MINI-Carplay-HUD-Installer");
        c.setRequestProperty("Accept", "application/vnd.github+json");
        return c;
    }

    private static byte[] readAll(InputStream in) throws IOException {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        byte[] buf = new byte[65536];
        int n;
        while ((n = in.read(buf)) > 0) b.write(buf, 0, n);
        return b.toByteArray();
    }

    /** GET 본문(문자열). 리다이렉트는 따라가되, 크로스호스트 리다이렉트는 수동 처리. */
    static byte[] get(String url, Log log) throws IOException {
        String u = url;
        for (int hop = 0; hop < 5; hop++) {
            HttpURLConnection c = open(u);
            int code = c.getResponseCode();
            if (code >= 300 && code < 400) {
                String loc = c.getHeaderField("Location");
                c.disconnect();
                if (loc == null) throw new IOException("리다이렉트에 Location 없음");
                u = loc;
                continue;
            }
            if (code != 200) {
                String err = "";
                try { if (c.getErrorStream() != null) err = new String(readAll(c.getErrorStream())); } catch (Exception ignored) {}
                c.disconnect();
                throw new IOException("HTTP " + code + " (" + u + ") " + err);
            }
            try (InputStream in = c.getInputStream()) { return readAll(in); }
            finally { c.disconnect(); }
        }
        throw new IOException("리다이렉트가 너무 많습니다");
    }

    // ---------------------------------------------------------------- 릴리스 조회

    /** 최신 릴리스에서 payload zip과 SHA256SUMS 자산 URL을 찾는다. */
    public static Release fetchLatest(Log log) throws IOException {
        String api = "https://api.github.com/repos/" + OWNER + "/" + REPO + "/releases/latest";
        if (log != null) log.line("최신 릴리스 확인: " + api);
        String json = new String(get(api, log), "UTF-8");
        Release r = parseRelease(json);
        if (r == null) throw new IOException("릴리스에 payload(.zip) 자산이 없습니다. 릴리스가 빌드 완료됐는지 확인하세요.");
        if (log != null) {
            log.line("태그: " + (r.tag == null ? "(없음)" : r.tag));
            log.line("payload: " + r.payloadUrl);
            log.line("checksums: " + (r.sumsUrl == null ? "(없음)" : r.sumsUrl));
        }
        return r;
    }

    /**
     * 사용 가능한 모든 릴리스를 최신순으로 돌려준다(앱에서 사용자가 선택). payload(.zip)
     * 자산이 있는 릴리스만 포함. GitHub 기본 정렬(최신 발행 먼저)을 유지한다.
     */
    public static List<Release> listReleases(Log log) throws IOException {
        String api = "https://api.github.com/repos/" + OWNER + "/" + REPO + "/releases?per_page=50";
        if (log != null) log.line("릴리스 목록 확인: " + api);
        String json = new String(get(api, log), "UTF-8");
        List<Release> out = new ArrayList<>();
        // 배열을 릴리스별로 나눈다: 각 릴리스 객체에 "tag_name"이 한 번씩 나타나므로
        // 한 tag_name 위치부터 다음 tag_name 직전까지가 그 릴리스의 범위(자산 포함).
        String key = "\"tag_name\"";
        List<Integer> starts = new ArrayList<>();
        int i = 0;
        while ((i = json.indexOf(key, i)) >= 0) { starts.add(i); i += key.length(); }
        for (int k = 0; k < starts.size(); k++) {
            int from = starts.get(k);
            int to = (k + 1 < starts.size()) ? starts.get(k + 1) : json.length();
            Release r = parseRelease(json.substring(from, to));
            if (r != null) out.add(r);
        }
        if (log != null) log.line("릴리스 " + out.size() + "개 발견.");
        return out;
    }

    /** JSON 조각(릴리스 1개 범위)에서 Release를 만든다. payload(.zip)가 없으면 null. */
    private static Release parseRelease(String json) {
        String tag = firstString(json, "tag_name");
        String payload = null, sums = null;
        for (String url : allStrings(json, "browser_download_url")) {
            String lower = url.toLowerCase();
            if (lower.endsWith("sha256sums.txt")) sums = url;
            else if (lower.endsWith(".zip")) payload = url;
        }
        return payload == null ? null : new Release(tag, payload, sums);
    }

    // ---------------------------------------------------------------- 다운로드 + 검증

    /** payload zip을 받아 SHA-256으로 검증한 바이트를 돌려준다. sums가 없으면 검증은 건너뛴다(로그로 알림). */
    public static byte[] download(Release r, Log log) throws IOException {
        String expected = null;
        if (r.sumsUrl != null) {
            String sums = new String(get(r.sumsUrl, log), "UTF-8");
            String fname = r.payloadUrl.substring(r.payloadUrl.lastIndexOf('/') + 1);
            expected = hashFor(sums, fname);
        }
        if (log != null) log.line("payload 다운로드 중…");
        byte[] zip = get(r.payloadUrl, log);
        String got = sha256(zip);
        if (expected != null) {
            if (!expected.equalsIgnoreCase(got))
                throw new IOException("SHA-256 불일치! 기대 " + expected.substring(0, 12) + "… 실제 " + got.substring(0, 12)
                        + "… — 손상/변조 가능성이 있어 설치를 중단합니다.");
            if (log != null) log.line("SHA-256 검증 완료: " + got.substring(0, 16) + "…");
        } else if (log != null) {
            log.line("경고: SHA256SUMS 자산이 없어 검증을 건너뜁니다 (" + got.substring(0, 16) + "…).");
        }
        return zip;
    }

    /** zip 안의 파일들을 destDir 아래로 푼다. zip-slip 방지. 푼 파일 수를 돌려준다. */
    public static int unzipTo(byte[] zip, java.io.File destDir, Log log) throws IOException {
        if (!destDir.exists() && !destDir.mkdirs()) throw new IOException("폴더를 만들 수 없습니다: " + destDir);
        String root = destDir.getCanonicalPath() + java.io.File.separator;
        int n = 0;
        try (ZipInputStream zin = new ZipInputStream(new java.io.ByteArrayInputStream(zip))) {
            ZipEntry e;
            while ((e = zin.getNextEntry()) != null) {
                java.io.File out = new java.io.File(destDir, e.getName());
                if (!out.getCanonicalPath().startsWith(root)) throw new IOException("안전하지 않은 zip 경로: " + e.getName());
                if (e.isDirectory()) { out.mkdirs(); continue; }
                java.io.File parent = out.getParentFile();
                if (parent != null) parent.mkdirs();
                try (java.io.OutputStream os = new java.io.FileOutputStream(out)) {
                    byte[] buf = new byte[65536];
                    int c;
                    while ((c = zin.read(buf)) > 0) os.write(buf, 0, c);
                }
                n++;
            }
        }
        if (log != null) log.line("압축 해제 완료: " + n + "개 파일 → " + destDir);
        return n;
    }

    // ---------------------------------------------------------------- 유틸

    public static String sha256(byte[] d) {
        try {
            byte[] h = MessageDigest.getInstance("SHA-256").digest(d);
            StringBuilder sb = new StringBuilder(h.length * 2);
            for (byte b : h) sb.append(Character.forDigit((b >> 4) & 0xf, 16)).append(Character.forDigit(b & 0xf, 16));
            return sb.toString();
        } catch (Exception e) { throw new RuntimeException(e); }
    }

    /** "<hash>  <filename>" 줄들에서 해당 파일의 해시를 찾는다. */
    static String hashFor(String sums, String filename) {
        for (String line : sums.split("\n")) {
            String s = line.trim();
            if (s.isEmpty()) continue;
            int sp = s.indexOf(' ');
            if (sp < 0) continue;
            String h = s.substring(0, sp).trim();
            String f = s.substring(sp).trim();
            while (f.startsWith("*") || f.startsWith(" ")) f = f.substring(1);
            if (f.equals(filename) || f.endsWith("/" + filename)) return h;
        }
        return null;  // 못 찾으면 검증 생략(위에서 경고)
    }

    // 간단한 JSON 문자열 값 추출(GitHub 릴리스 JSON 형식에 맞춤; 외부 라이브러리 불필요)
    static String firstString(String json, String key) {
        List<String> v = findStrings(json, key, true);
        return v.isEmpty() ? null : v.get(0);
    }
    static List<String> allStrings(String json, String key) { return findStrings(json, key, false); }

    private static List<String> findStrings(String json, String key, boolean first) {
        List<String> out = new ArrayList<>();
        String needle = "\"" + key + "\"";
        int i = 0;
        while ((i = json.indexOf(needle, i)) >= 0) {
            int j = i + needle.length();
            while (j < json.length() && (json.charAt(j) == ' ' || json.charAt(j) == ':' || json.charAt(j) == '\t')) j++;
            if (j < json.length() && json.charAt(j) == '"') {
                StringBuilder sb = new StringBuilder();
                j++;
                while (j < json.length()) {
                    char ch = json.charAt(j);
                    if (ch == '\\' && j + 1 < json.length()) {
                        char nx = json.charAt(j + 1);
                        switch (nx) { case 'n': sb.append('\n'); break; case 't': sb.append('\t'); break;
                            case 'r': sb.append('\r'); break; case '/': sb.append('/'); break;
                            case '"': sb.append('"'); break; case '\\': sb.append('\\'); break;
                            case 'u': if (j + 5 < json.length()) { sb.append((char) Integer.parseInt(json.substring(j + 2, j + 6), 16)); j += 4; } break;
                            default: sb.append(nx); }
                        j += 2; continue;
                    }
                    if (ch == '"') break;
                    sb.append(ch); j++;
                }
                out.add(sb.toString());
                if (first) return out;
            }
            i = j;
        }
        return out;
    }

    private Ota() {}
}
